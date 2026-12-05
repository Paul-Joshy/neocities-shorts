# neocities-shorts

Post a status or a short thought to your Neocities site from any terminal. Made for
[Termux](https://termux.dev) on Android, so you can update your site from your phone.

```sh
s making tea                  # set your status (no quotes needed)
t is ai the new religion      # post a short thought
t                             # asks "What's on your mind?" — type anything, apostrophes and all
s -l / t -l                   # show your status / the latest five thoughts
p                             # take a selfie for your page (needs Termux:API); p ~/pic.jpg posts a file
p at the beach                # words after any photo command become its description (alone, it asks; Enter skips)
f ramen at home               # a food photo (main camera) with a 🍜 sticker
o new jacket                  # an outfit photo (selfie camera; o -m for the main one) with a 👗 sticker
ss                            # on a Mac: a screenshot of the whole screen (ss -i: drag over an area)
ss                            # on the phone: posts the screenshot you just took (ss -n: waits for the next one;
                              #   installed in ~/.local/bin so Termux's own ss stays)
cam                           # on a Mac: a photo from the webcam (brew install imagesnap)
pm                            # the same with the main camera (shadows Android's pm, still at /system/bin/pm)
```

`status` and `thought` are longer names for `s` and `t`.

Each post shows a little progress bar: reading the site, writing, uploading.

## Voice notes

`v` opens a little recorder in your terminal, with mpv-style keys: `space` record / pause / resume, `s` stop, `p` play it back, `enter` send (asks for a title), `d` discard, `q` quit. Free Neocities sites can't hold audio, so recordings go to the [Internet Archive](https://archive.org) (free; get upload keys at archive.org/account/s3.php and put them in the config as `IA_ACCESS`, `IA_SECRET`, plus an `IA_PREFIX` like `yourname-voice`). Your site's `voice.json` gets a new entry so the recording shows up on your page. Needs `pkg install ffmpeg` and the Termux:API app with microphone permission.

## How it works

Your site keeps its status and short thoughts in two small data files, `updates.json`
and `thoughts.json`. A post reads them from your live site, adds your line, and uploads
them back to Neocities. Nothing else on the site is touched, and there's no git or
GitHub involved. If another computer normally builds your site, it can pick these posts
up from the live files before its next build.

## Set up on Termux

```sh
pkg install git python curl
git clone https://github.com/Paul-Joshy/neocities-shorts ~/neocities-shorts
~/neocities-shorts/install.sh
nano ~/.config/neocities-shorts/config      # fill in SITE_URL and NEOCITIES_API_KEY
```

Your API key is on your Neocities site's settings page. It stays in the config file on
your phone (readable only by you), and is only ever sent to Neocities.

Try it first without uploading anything:

```sh
thought --dry-run "hello from my phone"
```

## What your site needs

Every photo becomes a polaroid (square, white frame, the caption handwritten in
[Patrick Hand](https://fonts.google.com/specimen/Patrick+Hand), OFL, in `fonts/`; a caption over 28 characters goes on a yellow
sticky note stuck on the corner instead; captions are at most 25 words), uploaded to
`now/polaroids/` and listed in `now.json` (`{"photos": [{id, time, caption, src, tag}]}`, newest
first). When the whole site goes over 900 MB (Neocities' free plan is 1000 MB; set
`SPACE_LIMIT_MB` in the config to change it), the oldest polaroids are deleted to make room, but
the newest 10 always stay. The check runs after every post (photos, status, thoughts, voice notes); `shorts.py tidy` runs it on its own. The newest is also `now/photo.jpg`, and
`updates.json` → `photo` has its time, caption and path.


`updates.json` with a `status` object (`text`, `time`) and a `posts` list, and
`thoughts.json`, a list of `{id, time, text}`, newest first, read by your pages.

MIT licensed.
