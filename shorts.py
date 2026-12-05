#!/usr/bin/env python3
"""neocities-shorts: post a status or a short thought to a Neocities site from any
terminal (made for Termux), without rebuilding the site.

  s making tea               set your status           (s alone asks you, any characters fine)
  t a short thought          post a thought            (t alone asks you)
  s -l / t -l                show the status / the latest five thoughts
  t '$ ls -la'               post a shell one-liner    (or type it at the t prompt)
  p                          take a selfie and post it as a polaroid on your /now page
  pm                         the same with the main camera
  p ~/pic.jpg                post an existing image instead
  p at the beach             words after it become the photo's description (alone, it asks; Enter skips)
  f / f ramen at home        a food photo (main camera), with a 🍜 sticker
  o / o new jacket           an outfit photo (selfie camera; o -m for the main one), with a 👗 sticker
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
import time, datetime as dt, json, os, re, shutil, subprocess, sys, tempfile, urllib.request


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
    tidy(dry, quiet=True)

STACK = 'now/polaroids'      # folder on the site for the polaroids
SPACE_MB = 900               # when the whole site is bigger than this, the oldest polaroids go (Neocities' free plan is 1000 MB)
MIN_KEEP = 10                # never delete the newest ten, whatever the space
FONT = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'fonts', 'PatrickHand-Regular.ttf')

STRIP_CHARS = 28        # a caption longer than this goes on a sticky note instead of the white strip
MAX_WORDS = 25          # the most words a caption can have

def polaroid(raw, out, caption, when):
    """Square crop, a touch of warmth, a white frame, and the caption handwritten underneath.
    A caption too long for the strip is written on a yellow sticky note stuck on the corner."""
    short = len(caption) <= STRIP_CHARS
    base = ['magick', raw, '-auto-orient', '-strip', '-resize', '900x900^', '-gravity', 'center',
            '-extent', '900x900', '-modulate', '102,92', '-fill', '#f3e2c8', '-colorize', '6%',
            '-bordercolor', '#fbf9f3', '-border', '44', '-gravity', 'south', '-background', '#fbf9f3',
            '-splice', '0x190', '-font', FONT]
    if short:
        return subprocess.run(base + [
            '-fill', '#2b2b2b', '-pointsize', '64', '-gravity', 'southwest', '-annotate', '+52+92', caption,
            '-fill', '#9a948a', '-pointsize', '38', '-gravity', 'southeast', '-annotate', '+52+48', when,
            '-quality', '84', out], capture_output=True, text=True)
    note = ['(', '-size', '360x330', '-background', '#fff27a', '-fill', '#2b2b2b', '-font', FONT,
            '-gravity', 'center', 'caption:' + caption, '-bordercolor', '#fff27a', '-border', '28x34',
            '-gravity', 'north', '(', '-size', '416x30', 'gradient:#f5e45e-#fff27a', ')', '-composite',   # the sticky edge
            '-background', 'none', '-rotate', '-5',
            '(', '+clone', '-background', '#00000066', '-shadow', '60x7+5+8', ')', '+swap',
            '-background', 'none', '-layers', 'merge', '+repage', ')']
    return subprocess.run(base + [
        '-fill', '#9a948a', '-pointsize', '38', '-gravity', 'southwest', '-annotate', '+52+70', when,
        *note, '-gravity', 'southeast', '-geometry', '+18+28', '-composite',
        '-quality', '84', out], capture_output=True, text=True)

def too_long(caption):
    n = len(caption.split())
    return f'That caption is {n} words; keep it to {MAX_WORDS}.' if n > MAX_WORDS else ''

def site_files(cfg):
    """Every file on the site and its size in bytes, from the Neocities API."""
    r = subprocess.run(['curl', '-sS', '--fail', '-H', f'Authorization: Bearer {cfg["NEOCITIES_API_KEY"]}',
                        'https://neocities.org/api/list'], capture_output=True, text=True)
    return {f['path']: f.get('size', 0) for f in json.loads(r.stdout)['files'] if not f['is_directory']}

def make_room(cfg, photos, incoming=0):
    """Split photos (newest first) into the ones to keep and the oldest ones to delete so the
    site stays under SPACE_MB. incoming: bytes about to be uploaded. Returns (keep, drop, MB used after)."""
    try: files = site_files(cfg)
    except Exception: return photos, [], None                # can't check right now; delete nothing
    limit = float(cfg.get('SPACE_LIMIT_MB') or SPACE_MB) * 1e6
    total = sum(files.values()) + incoming
    keep = list(photos); drop = []
    while total > limit and len(keep) > MIN_KEEP:
        old = keep.pop(); drop.append(old); total -= files.get(old['src'], 0)
    return keep, drop, total / 1e6

def delete(cfg, names, dry):
    if dry or not names: return
    args = ['curl', '-sS', '-H', f'Authorization: Bearer {cfg["NEOCITIES_API_KEY"]}']
    for n in names: args += ['-d', f'filenames[]={n}']
    subprocess.run(args + ['https://neocities.org/api/delete'], capture_output=True, text=True)

SHOT_DIRS = ['~/storage/pictures/Screenshots', '~/storage/dcim/Screenshots',
             '~/storage/shared/Pictures/Screenshots', '~/storage/shared/DCIM/Screenshots']

def screenshots():
    found = {}
    for d in SHOT_DIRS:
        d = os.path.expanduser(d)
        if os.path.isdir(d):
            for f in os.listdir(d):
                path = os.path.join(d, f)
                if f.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')): found[os.path.realpath(path)] = path
    return sorted(found.values(), key=os.path.getmtime, reverse=True)

def phone_screenshot(wait):
    """Termux can't take screenshots, so use the newest one you took with the buttons;
    wait=True waits (up to 3 minutes) for the next one instead."""
    if not any(os.path.isdir(os.path.expanduser(d)) for d in SHOT_DIRS):
        sys.exit('No screenshots folder found (run termux-setup-storage once)')
    have = screenshots()
    if wait:
        sys.stdout.write('\r\033[KTake a screenshot now (power + volume down); waiting…'); sys.stdout.flush()
        seen, end = set(have), time.time() + 180
        while time.time() < end:
            time.sleep(1)
            new = [f for f in screenshots() if f not in seen]
            if new: time.sleep(1.5); return new[0], 'got it'          # let Android finish writing it
        sys.exit('\nNo new screenshot in 3 minutes')
    if not have: sys.exit('No screenshots yet: take one (power + volume down), then run ss again, or ss -n to wait for one')
    age = time.time() - os.path.getmtime(have[0])
    ago = f'{int(age // 60)} min ago' if age < 3600 else f'{int(age // 3600)} h ago' if age < 86400 else f'{int(age // 86400)} days ago'
    return have[0], f'your newest screenshot, from {ago}'

def ask_caption():
    if not sys.stdin.isatty(): return ''
    sys.stdout.write('\r\033[K')                            # clear the progress bar's line first
    while True:
        try: caption = input(f'Description, up to {MAX_WORDS} words (Enter to skip): ').strip()
        except (EOFError, KeyboardInterrupt): print(); return ''
        if not too_long(caption): return caption
        print(too_long(caption) + ' Try again.')

def photo(args, dry):
    """Take a photo (or use the image given), clean it, and post it: as the /now page's photo,
    as a polaroid with an optional one-line caption (--food / --outfit add a sticker)."""
    cfg = config()
    if not dry and not cfg['NEOCITIES_API_KEY']: sys.exit('No NEOCITIES_API_KEY; add it to ~/.config/neocities-shorts/config')
    tmp = tempfile.mkdtemp(); raw = os.path.join(tmp, 'raw.jpg'); out = os.path.join(tmp, 'photo.jpg')
    shot = ''
    tag = 'food' if '--food' in args else 'outfit' if '--outfit' in args else None
    words = [a for a in args if not a.startswith('-')]
    given = [w for w in words[:1] if os.path.isfile(os.path.expanduser(w))]   # an image to post instead
    caption = ' '.join(words[len(given):]).strip()
    if too_long(caption): sys.exit(too_long(caption))
    bar = Bar(['taking the photo' if not given else 'reading the photo', 'cleaning it up', 'reading the site', 'uploading'])
    bar.next()
    if given:
        raw = os.path.expanduser(given[0])
        if not os.path.isfile(raw): sys.exit(f'No such file: {raw}')
    elif '-s' in args and not shutil.which('screencapture'):   # the phone: Android won't let Termux grab the screen
        raw, shot = phone_screenshot('-n' in args)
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
    if not caption and not words: caption = ask_caption()
    bar.next()
    # a polaroid: upright, no metadata (no location, no camera details), web-sized
    stamp = now_iso(); pid = re.sub(r'\D', '', stamp[:19])
    r = polaroid(raw, out, caption, dt.datetime.now().strftime('%-d %b'))
    if r.returncode: sys.exit(f'Could not process the photo: {r.stderr.strip()}')
    bar.next()
    try: now = fetch(cfg, 'now.json')
    except SystemExit: now = {}
    updates = fetch(cfg, 'updates.json')
    path = f'{STACK}/{pid}.jpg'
    items = [{'id': pid, 'time': stamp, 'caption': caption, 'src': path, 'tag': tag}] + now.get('photos', [])
    now['photos'], old, _ = make_room(cfg, items, 2 * os.path.getsize(out)) if cfg['NEOCITIES_API_KEY'] else (items, [], None)
    updates['photo'] = {'time': stamp, 'caption': caption, 'src': path}
    json.dump(now, open(os.path.join(tmp, 'now.json'), 'w'), ensure_ascii=False)
    json.dump(updates, open(os.path.join(tmp, 'updates.json'), 'w'), ensure_ascii=False)
    bar.next()
    upload(cfg, {path: out, 'now/photo.jpg': out, 'now.json': os.path.join(tmp, 'now.json'),
                 'updates.json': os.path.join(tmp, 'updates.json')}, dry)
    delete(cfg, [o['src'] for o in old], dry)
    what = {'food': '🍜 food polaroid', 'outfit': '👗 outfit polaroid'}.get(tag, 'polaroid')
    bar.done(f'✓ {what} posted' + (f' ({shot})' if shot else '') + (f': {caption}' if caption else '') + (f' (dry run: nothing uploaded; it is {out})' if dry else ''))

def show(kind):
    cfg = config()
    if kind == 'status':
        s = fetch(cfg, 'updates.json').get('status')
        print(f"{s['time'][:16].replace('T', ' ')}  {s['text']}" if s else 'no status yet')
    else:
        for t in fetch(cfg, 'thoughts.json')[:5]: print(f"{t['time'][:16].replace('T', ' ')}  {t['text']}")

def tidy(dry, quiet=False):
    """Delete the oldest polaroids if the site is over its space limit. Runs after every post
    (s, t, v, and the photo commands) and every Mac publish; quiet: say something only if it deletes."""
    cfg = config()
    def say(msg, fail=False):
        if not quiet or not fail and 'deleted' in msg: print(msg)
    if not cfg['NEOCITIES_API_KEY']: return say('No NEOCITIES_API_KEY', True)
    try: now = json.load(urllib.request.urlopen(cfg['SITE_URL'] + f'now.json?t={int(dt.datetime.now().timestamp())}', timeout=20))
    except Exception: return say('Could not read now.json; deleted nothing', True)
    keep, drop, used = make_room(cfg, now.get('photos', []))
    if used is None: return say("Could not read the site's file list; deleted nothing", True)
    if not drop: return say(f'✓ space ok: {used:.0f} MB used')
    now['photos'] = keep
    tmp = tempfile.mkdtemp(); json.dump(now, open(os.path.join(tmp, 'now.json'), 'w'), ensure_ascii=False)
    try: upload(cfg, {'now.json': os.path.join(tmp, 'now.json')}, dry)
    except SystemExit: return say('Could not update now.json; deleted nothing', True)
    delete(cfg, [d['src'] for d in drop], dry)
    say(f'✓ deleted the {len(drop)} oldest polaroid(s) to make room: {used:.0f} MB used' + (' (dry run)' if dry else ''))

if __name__ == '__main__':
    args = sys.argv[1:]
    dry = '--dry-run' in args; args = [a for a in args if a != '--dry-run']
    if args[:1] == ['photo']: photo(args[1:], dry); sys.exit()
    if args[:1] == ['tidy']: tidy(dry); sys.exit()
    if not args or args[0] not in ('status', 'thought'): sys.exit(__doc__)
    kind, rest = args[0], args[1:]
    if rest[:1] in (['-l'], ['--list']): show(kind); sys.exit()
    text = ' '.join(rest).strip()
    if not text:                        # nothing given: ask, so any characters are fine
        try: text = input("What's on your mind? " if kind == 'thought' else "What are you up to? ").strip()
        except (EOFError, KeyboardInterrupt): print(); sys.exit()
        if not text: sys.exit('Nothing to post')
    post(kind, text, dry)
