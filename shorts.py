#!/usr/bin/env python3
"""neocities-shorts: post a status or a short thought to a Neocities site from any
terminal (made for Termux), without rebuilding the site.

  s making tea               set your status           (s alone asks you, any characters fine)
  t a short thought          post a thought            (t alone asks you)
  s -l / t -l                show the status / the latest five thoughts
  t '$ ls -la'               post a shell one-liner    (or type it at the t prompt)
  p                          take a selfie and make it your /now page's photo
  pm                         the same with the main camera
  p ~/pic.jpg                post an existing image instead
  ss / ss -i                 (macOS) a screenshot of the whole screen / of an area you drag over
  cam                        (macOS) a photo from the webcam (needs imagesnap)
  status / thought           longer names for s / t

It reads the small data files your site uses (updates.json, thoughts.json), adds your
post, and uploads them straight back to Neocities. Nothing else on the site is touched,
and no git or GitHub is needed. Add --dry-run to try it without uploading.

Settings, in ~/.config/neocities-shorts/config (KEY=value lines):
  SITE_URL=https://yoursite.neocities.org/
  NEOCITIES_API_KEY=...                     from your site's settings (or set it in the environment)
"""
import datetime as dt, json, os, re, shutil, subprocess, sys, tempfile, urllib.request


def config():
    cfg = {}
    path = os.path.expanduser('~/.config/neocities-shorts/config')
    if os.path.exists(path):
        for line in open(path):
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1); cfg[k.strip()] = v.strip().strip('"')
    cfg['NEOCITIES_API_KEY'] = os.environ.get('NEOCITIES_API_KEY', cfg.get('NEOCITIES_API_KEY', ''))
    cfg['SITE_URL'] = cfg.get('SITE_URL', '').rstrip('/') + '/'
    return cfg

class Bar:
    def __init__(self, steps): self.steps, self.i, self.tty = steps, 0, sys.stdout.isatty()
    def next(self, label=None):
        self.i += 1
        n, width = len(self.steps), 20
        filled = width * self.i // n
        text = f'[{"█" * filled}{"░" * (width - filled)}] {label or self.steps[self.i - 1]}'
        if self.tty: sys.stdout.write('\r\033[K' + text[:shutil.get_terminal_size((80, 20)).columns - 1]); sys.stdout.flush()
    def done(self, msg):
        if self.tty: sys.stdout.write('\r\033[K')
        print(msg)

def fetch(cfg, name):
    url = cfg['SITE_URL'] + f'{name}?t={int(dt.datetime.now().timestamp())}'
    try: return json.load(urllib.request.urlopen(url, timeout=20))
    except Exception as e: sys.exit(f'Could not read {url}: {e}')

def now_iso(): return dt.datetime.now().astimezone().strftime('%Y-%m-%dT%H:%M:%S%z')

def upload(cfg, files, dry):
    if dry: return
    args = ['curl', '-sS', '-H', f'Authorization: Bearer {cfg["NEOCITIES_API_KEY"]}']
    for name, path in files.items(): args += ['-F', f'{name}=@{path}']
    out = subprocess.run(args + ['https://neocities.org/api/upload'], capture_output=True, text=True).stdout
    try: ok = json.loads(out).get('result') == 'success'
    except Exception: ok = False
    if not ok: sys.exit(f'Neocities upload failed: {out.strip()}')

def post(kind, text, dry):
    cfg = config()
    if not dry and not cfg['NEOCITIES_API_KEY']: sys.exit('No NEOCITIES_API_KEY; add it to ~/.config/neocities-shorts/config')
    if not cfg['SITE_URL'].startswith('http'): sys.exit('Set SITE_URL in ~/.config/neocities-shorts/config')
    bar = Bar(['reading the site', 'writing', 'uploading'])
    bar.next(); updates = fetch(cfg, 'updates.json')
    thoughts = fetch(cfg, 'thoughts.json') if kind == 'thought' else None
    bar.next()
    tmp = tempfile.mkdtemp(); files = {}
    when = now_iso()
    if kind == 'status':
        updates['status'] = {'text': text, 'time': when}
    else:
        new = {'id': dt.datetime.now().strftime('t-%Y%m%d%H%M'), 'time': when, 'text': text}
        thoughts = [new] + [t for t in thoughts if t.get('id') != new['id']]
        json.dump(thoughts, open(os.path.join(tmp, 'thoughts.json'), 'w'), ensure_ascii=False)
        files['thoughts.json'] = os.path.join(tmp, 'thoughts.json')
        entry = {'section': 'Showerthoughts', 'title': text[:69] + ('…' if len(text) > 69 else ''),
                 'url': cfg['SITE_URL'] + 'showerthoughts.html#' + new['id'], 'date': when}
        updates['posts'] = [p for p in updates.get('posts', []) if p.get('section') != 'Showerthoughts'] + [entry]
    json.dump(updates, open(os.path.join(tmp, 'updates.json'), 'w'), ensure_ascii=False)
    files['updates.json'] = os.path.join(tmp, 'updates.json')
    bar.next(); upload(cfg, files, dry)
    bar.done(f'✓ {kind} posted{" (dry run: nothing uploaded; files in " + tmp + ")" if dry else ""}: {text}')

def photo(args, dry):
    """Take a photo (or use the image given), clean it, and make it the /now page's photo."""
    cfg = config()
    if not dry and not cfg['NEOCITIES_API_KEY']: sys.exit('No NEOCITIES_API_KEY; add it to ~/.config/neocities-shorts/config')
    tmp = tempfile.mkdtemp(); raw = os.path.join(tmp, 'raw.jpg'); out = os.path.join(tmp, 'photo.jpg')
    given = [a for a in args if not a.startswith('-')]
    bar = Bar(['taking the photo' if not given else 'reading the photo', 'cleaning it up', 'reading the site', 'uploading'])
    bar.next()
    if given:
        raw = os.path.expanduser(given[0])
        if not os.path.isfile(raw): sys.exit(f'No such file: {raw}')
    elif '-s' in args:                       # a screenshot (macOS): the whole screen, or -i to drag over an area
        raw = os.path.join(tmp, 'raw.png')
        subprocess.run(['screencapture', '-x'] + (['-i'] if '-i' in args else []) + [raw])
        if not os.path.isfile(raw): sys.exit('No screenshot taken (does your terminal have Screen Recording permission?)')
    elif '-w' in args:                       # the webcam (macOS, needs imagesnap)
        raw = os.path.join(tmp, 'raw.jpg')
        subprocess.run(['imagesnap', '-q', '-w', '1', raw], capture_output=True, timeout=30)
        if not os.path.isfile(raw): sys.exit('The webcam gave nothing back (does your terminal have Camera permission?)')
    else:
        cam = '0' if '-m' in args else '1'    # selfie camera by default; -m (pm) for the main camera
        subprocess.run(['termux-camera-photo', '-c', cam, raw], capture_output=True, timeout=60)
        if not os.path.isfile(raw) or os.path.getsize(raw) == 0: sys.exit('The camera gave nothing back (is the Termux:API app allowed to use the camera?)')
    bar.next()
    # upright, no metadata (no location, no camera details), web-sized
    r = subprocess.run(['magick', raw, '-auto-orient', '-strip', '-resize', '1600x1600>', '-quality', '82', out], capture_output=True, text=True)
    if r.returncode: sys.exit(f'Could not process the photo: {r.stderr.strip()}')
    bar.next(); updates = fetch(cfg, 'updates.json')
    updates['photo'] = {'time': now_iso()}
    json.dump(updates, open(os.path.join(tmp, 'updates.json'), 'w'), ensure_ascii=False)
    bar.next(); upload(cfg, {'now/photo.jpg': out, 'updates.json': os.path.join(tmp, 'updates.json')}, dry)
    bar.done(f'✓ photo posted{" (dry run: nothing uploaded; it is " + out + ")" if dry else ""}')

def show(kind):
    cfg = config()
    if kind == 'status':
        s = fetch(cfg, 'updates.json').get('status')
        print(f"{s['time'][:16].replace('T', ' ')}  {s['text']}" if s else 'no status yet')
    else:
        for t in fetch(cfg, 'thoughts.json')[:5]: print(f"{t['time'][:16].replace('T', ' ')}  {t['text']}")

if __name__ == '__main__':
    args = sys.argv[1:]
    dry = '--dry-run' in args; args = [a for a in args if a != '--dry-run']
    if args[:1] == ['photo']: photo(args[1:], dry); sys.exit()
    if not args or args[0] not in ('status', 'thought'): sys.exit(__doc__)
    kind, rest = args[0], args[1:]
    if rest[:1] in (['-l'], ['--list']): show(kind); sys.exit()
    text = ' '.join(rest).strip()
    if not text:                        # nothing given: ask, so any characters are fine
        try: text = input("What's on your mind? " if kind == 'thought' else "What are you up to? ").strip()
        except (EOFError, KeyboardInterrupt): print(); sys.exit()
        if not text: sys.exit('Nothing to post')
    post(kind, text, dry)
