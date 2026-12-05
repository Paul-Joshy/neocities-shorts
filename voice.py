#!/usr/bin/env python3
"""v: record a voice note on your phone (Termux) and post it to your site.

Keys, mpv-style:
  space   record / pause / resume
  s       stop (finish the recording)
  p       play it back
  enter   send it (asks for a title)
  d       discard and start over
  q       quit

The audio goes to the Internet Archive (free; Neocities' free plan can't hold audio),
and your site's voice.json gets a new entry so it shows up under Voice recordings.
Needs the Termux:API app (with microphone permission) and ffmpeg.

Settings, in ~/.config/neocities-shorts/config:
  SITE_URL, NEOCITIES_API_KEY       as for s and t
  IA_ACCESS=... IA_SECRET=...       your archive.org upload keys (archive.org/account/s3.php)
  IA_PREFIX=yourname-voice          start of each recording's archive.org name
"""
import curses, datetime as dt, json, os, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from shorts import config, fetch, upload, now_iso, tidy  # noqa: E402

class Recorder:
    def __init__(self):
        self.dir = tempfile.mkdtemp(prefix='voice-')
        self.parts, self.state, self.elapsed, self.since = [], 'ready', 0.0, None
        self.final = None

    def _start_part(self):
        part = os.path.join(self.dir, f'part{len(self.parts):03d}.m4a')
        subprocess.run(['termux-microphone-record', '-q'], capture_output=True)
        subprocess.run(['termux-microphone-record', '-f', part, '-e', 'aac', '-b', '64', '-c', '1', '-l', '0'], capture_output=True)
        self.parts.append(part); self.since = time.time()

    def _stop_part(self):
        subprocess.run(['termux-microphone-record', '-q'], capture_output=True)
        if self.since: self.elapsed += time.time() - self.since
        self.since = None
        time.sleep(0.4)                      # let the file finish writing

    def toggle(self):
        if self.state in ('ready', 'paused'): self._start_part(); self.state = 'recording'
        elif self.state == 'recording': self._stop_part(); self.state = 'paused'

    def stop(self):
        if self.state == 'recording': self._stop_part()
        if self.state in ('recording', 'paused'):
            self.state = 'joining'
            self.final = self._join(); self.state = 'stopped' if self.final else 'failed'

    def _join(self):
        parts = [p for p in self.parts if os.path.exists(p) and os.path.getsize(p) > 0]
        if not parts: return None
        listing = os.path.join(self.dir, 'parts.txt')
        open(listing, 'w').write(''.join(f"file '{p}'\n" for p in parts))
        out = os.path.join(self.dir, 'voice.ogg')
        # one small Opus file: mono, speech-friendly bitrate
        r = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', listing,
                            '-ac', '1', '-c:a', 'libopus', '-b:a', '32k', out], capture_output=True)
        if r.returncode == 0 and os.path.exists(out): return out
        out = os.path.join(self.dir, 'voice.m4a')   # no Opus encoder: keep the AAC as it is
        r = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', listing, '-c', 'copy', out],
                           capture_output=True)
        return out if r.returncode == 0 else None

    def seconds(self):
        return self.elapsed + (time.time() - self.since if self.since else 0)

    def discard(self):
        if self.state == 'recording': self._stop_part()
        shutil.rmtree(self.dir, ignore_errors=True); self.__init__()

def send(path, title, seconds, dry):
    cfg = config()
    need = [k for k in ('IA_ACCESS', 'IA_SECRET', 'NEOCITIES_API_KEY') if not cfg.get(k)]
    if need and not dry: raise RuntimeError('missing in config: ' + ', '.join(need))
    stamp = dt.datetime.now()
    ident = f"{cfg.get('IA_PREFIX', 'neocities-voice')}-{stamp:%Y%m%d-%H%M%S}"
    name = 'voice' + os.path.splitext(path)[1]
    if not dry:
        meta = lambda v: 'uri(' + urllib.parse.quote(v) + ')'
        r = subprocess.run(['curl', '-sS', '--fail', '--location', '-X', 'PUT', '--upload-file', path,
                            '-H', f"authorization: LOW {cfg['IA_ACCESS']}:{cfg['IA_SECRET']}",
                            '-H', 'x-amz-auto-make-bucket:1', '-H', 'x-archive-meta-mediatype:audio',
                            '-H', 'x-archive-meta-collection:opensource_audio',
                            '-H', f'x-archive-meta-title:{meta(title)}', '-H', 'x-archive-meta-subject:voice note',
                            f'https://s3.us.archive.org/{ident}/{name}'], capture_output=True, text=True)
        if r.returncode: raise RuntimeError('Internet Archive upload failed: ' + (r.stderr or r.stdout).strip()[:200])
    try: voices = fetch(cfg, 'voice.json')
    except SystemExit: voices = []
    entry = {'id': ident, 'title': title, 'time': now_iso(), 'seconds': round(seconds),
             'url': f'https://archive.org/download/{ident}/{name}', 'page': f'https://archive.org/details/{ident}'}
    voices = [entry] + [v for v in voices if v.get('id') != ident]
    updates = fetch(cfg, 'updates.json')
    updates['posts'] = [p for p in updates.get('posts', []) if p.get('section') != 'Voice recordings'] + [{
        'section': 'Voice recordings', 'title': title, 'url': cfg['SITE_URL'] + 'voice/#' + ident, 'date': entry['time']}]
    tmp = tempfile.mkdtemp()
    json.dump(voices, open(os.path.join(tmp, 'voice.json'), 'w'), ensure_ascii=False)
    json.dump(updates, open(os.path.join(tmp, 'updates.json'), 'w'), ensure_ascii=False)
    upload(cfg, {'voice.json': os.path.join(tmp, 'voice.json'), 'updates.json': os.path.join(tmp, 'updates.json')}, dry)
    return entry

def tui(scr, dry):
    curses.curs_set(0); scr.nodelay(True); scr.timeout(200)
    curses.use_default_colors()
    for i, c in enumerate((curses.COLOR_RED, curses.COLOR_GREEN, curses.COLOR_YELLOW), 1): curses.init_pair(i, c, -1)
    rec, note = Recorder(), ''
    while True:
        scr.erase(); h, w = scr.getmaxyx()
        secs = rec.seconds(); clock = f'{int(secs // 60):02d}:{int(secs % 60):02d}'
        dot = {'recording': ('● REC', 1), 'paused': ('❚❚ PAUSED', 3), 'stopped': ('■ READY TO SEND', 2),
               'ready': ('○ READY', 0), 'joining': ('… JOINING', 3), 'failed': ('✗ COULD NOT SAVE', 1)}[rec.state]
        blink = rec.state != 'recording' or int(time.time() * 2) % 2 == 0
        scr.addstr(1, 2, '🎙  voice note' + ('  (dry run)' if dry else ''), curses.A_BOLD)
        if blink: scr.addstr(3, 2, dot[0], curses.color_pair(dot[1]) | curses.A_BOLD)
        scr.addstr(3, 20, clock, curses.A_BOLD)
        bar = min(w - 6, 40); filled = int(bar * (secs % 60) / 60) if rec.state == 'recording' else 0
        scr.addstr(5, 2, '▕' + '█' * filled + '░' * (bar - filled) + '▏')
        keys = 'space rec/pause · s stop · p play · enter send · d discard · q quit'
        scr.addstr(7, 2, keys[:w - 4], curses.A_DIM)
        if note: scr.addstr(9, 2, note[:w - 4])
        scr.refresh()
        k = scr.getch()
        if k == -1: continue
        ch = chr(k) if 0 <= k < 256 else ''
        if ch == ' ': rec.toggle(); note = ''
        elif ch == 's': rec.stop(); note = 'saved. p to listen, enter to send' if rec.final else note
        elif ch == 'p' and rec.final:
            subprocess.run(['termux-media-player', 'play', rec.final], capture_output=True); note = 'playing… (p again to replay)'
        elif ch == 'd': rec.discard(); note = 'discarded'
        elif k in (10, 13, curses.KEY_ENTER):
            if rec.state in ('recording', 'paused'): rec.stop()
            if not rec.final: note = 'record something first'; continue
            scr.nodelay(False); curses.echo(); curses.curs_set(1)
            scr.addstr(9, 2, ' ' * (w - 4)); scr.addstr(9, 2, 'title: ')
            title = scr.getstr(9, 9, 120).decode('utf-8', 'replace').strip() or f'Voice note, {dt.datetime.now():%-d %b %H:%M}'
            curses.noecho(); curses.curs_set(0); scr.nodelay(True)
            scr.addstr(10, 2, 'sending…'); scr.refresh()
            try:
                send(rec.final, title, rec.seconds(), dry)
                return f'✓ sent: {title}' + (' (dry run: nothing uploaded)' if dry else '')
            except Exception as e:
                note = f'✗ {e}'
        elif ch == 'q':
            rec.discard(); return 'bye'

if __name__ == '__main__':
    dry = '--dry-run' in sys.argv
    msg = curses.wrapper(tui, dry); print(msg)
    if msg.startswith('✓'): tidy(dry, quiet=True)      # outside the TUI so its message shows cleanly
