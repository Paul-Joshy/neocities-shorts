#!/usr/bin/env python3
"""neocities-shorts: post a status or a short thought to a Neocities site from any
terminal (made for Termux), without rebuilding the site.

  status "making tea"        set your status          status    show it
  thought "a short thought"  post a thought           thought   show the latest five
  thought '$ ls -la'         post a shell one-liner

It edits status.org / thoughts.org in your site's git repo, commits and pushes, then
uploads the small data files the site reads (updates.json, thoughts.json) straight to
Neocities. Nothing else on the site is touched. Add --dry-run to try it without
pushing or uploading.

Settings, in ~/.config/neocities-shorts/config (KEY=value lines):
  BLOG_REPO=~/blog                          your site's git repo (holds status.org, thoughts.org)
  SITE_URL=https://yoursite.neocities.org/
  NEOCITIES_API_KEY=...                     from your site's settings (or set it in the environment)
"""
import datetime as dt, json, os, re, shutil, subprocess, sys, tempfile, urllib.request

DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
LINE = re.compile(r'^- <([^>]+)> (.+)$')

def config():
    cfg = {}
    path = os.path.expanduser('~/.config/neocities-shorts/config')
    if os.path.exists(path):
        for line in open(path):
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1); cfg[k.strip()] = v.strip().strip('"')
    cfg['NEOCITIES_API_KEY'] = os.environ.get('NEOCITIES_API_KEY', cfg.get('NEOCITIES_API_KEY', ''))
    cfg['BLOG_REPO'] = os.path.expanduser(cfg.get('BLOG_REPO', '~/blog'))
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

def git(repo, *args):
    r = subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True)
    if r.returncode: sys.exit(f'git {" ".join(args)} failed:\n{r.stderr.strip()}')
    return r.stdout

def entries(path):
    if not os.path.exists(path): return []
    return [(m.group(1), m.group(2).strip()) for m in map(LINE.match, open(path, encoding='utf-8')) if m]

def stamp(now):     return f'{now:%Y-%m-%d} {DAYS[now.weekday()]} {now:%H:%M}'
def parse(stamp_):  return dt.datetime.strptime(stamp_[:10] + stamp_[14:], '%Y-%m-%d %H:%M').astimezone()
def iso(stamp_):    return parse(stamp_).strftime('%Y-%m-%dT%H:%M:%S%z')
def tid(stamp_):    return parse(stamp_).strftime('t-%Y%m%d%H%M')

def add_line(path, title, text):
    """Add a line at the top of the list (newest first), keeping the header."""
    lines = open(path, encoding='utf-8').read().splitlines() if os.path.exists(path) else [f'#+title: {title}', '']
    first = next((i for i, l in enumerate(lines) if l.startswith('- <')), len(lines))
    lines.insert(first, f'- <{stamp(dt.datetime.now().astimezone())}> {text}')
    open(path, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')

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
    repo = cfg['BLOG_REPO']
    if not os.path.isdir(os.path.join(repo, '.git')): sys.exit(f'{repo} is not a git repo; set BLOG_REPO in the config')
    if not dry and not cfg['NEOCITIES_API_KEY']: sys.exit('No NEOCITIES_API_KEY; add it to ~/.config/neocities-shorts/config')
    if not cfg['SITE_URL'].startswith('http'): sys.exit('Set SITE_URL in ~/.config/neocities-shorts/config')
    org = os.path.join(repo, 'status.org' if kind == 'status' else 'thoughts.org')
    bar = Bar(['pulling', 'writing', 'committing', 'pushing', 'uploading'])
    bar.next(); git(repo, 'pull', '--rebase', '--autostash', '-q')
    bar.next(); add_line(org, 'Status history' if kind == 'status' else 'Showerthoughts', text)
    bar.next(); git(repo, 'add', os.path.basename(org)); git(repo, 'commit', '-q', '-m', f'{kind} from the phone')
    bar.next()
    if not dry: git(repo, 'push', '-q')
    bar.next()
    # the data files the site reads
    tmp = tempfile.mkdtemp()
    updates = json.load(urllib.request.urlopen(cfg['SITE_URL'] + f'updates.json?t={int(dt.datetime.now().timestamp())}'))
    files = {}
    if kind == 'status':
        when, said = entries(org)[0]
        updates['status'] = {'text': said, 'time': iso(when)}
    else:
        thoughts = [{'id': tid(w), 'time': iso(w), 'text': t} for w, t in entries(org)]
        json.dump(thoughts, open(os.path.join(tmp, 'thoughts.json'), 'w'), ensure_ascii=False)
        files['thoughts.json'] = os.path.join(tmp, 'thoughts.json')
        newest = thoughts[0]
        entry = {'section': 'Showerthoughts', 'title': newest['text'][:69] + ('…' if len(newest['text']) > 69 else ''),
                 'url': cfg['SITE_URL'] + 'showerthoughts.html#' + newest['id'], 'date': newest['time']}
        updates['posts'] = [p for p in updates.get('posts', []) if p.get('section') != 'Showerthoughts'] + [entry]
    json.dump(updates, open(os.path.join(tmp, 'updates.json'), 'w'), ensure_ascii=False)
    files['updates.json'] = os.path.join(tmp, 'updates.json')
    upload(cfg, files, dry)
    bar.done(f'✓ {kind} posted{" (dry run: not pushed or uploaded; files in " + tmp + ")" if dry else ""}: {text}')

def show(kind):
    cfg = config()
    subprocess.run(['git', '-C', cfg['BLOG_REPO'], 'pull', '--rebase', '--autostash', '-q'], capture_output=True)
    items = entries(os.path.join(cfg['BLOG_REPO'], 'status.org' if kind == 'status' else 'thoughts.org'))
    if not items: print(f'no {kind} yet'); return
    for when, text in items[:1 if kind == 'status' else 5]: print(f'{when}  {text}')

if __name__ == '__main__':
    args = sys.argv[1:]
    dry = '--dry-run' in args; args = [a for a in args if a != '--dry-run']
    if not args or args[0] not in ('status', 'thought'): sys.exit(__doc__)
    kind, text = args[0], ' '.join(args[1:]).strip()
    post(kind, text, dry) if text else show(kind)
