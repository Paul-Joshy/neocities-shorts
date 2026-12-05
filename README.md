# neocities-shorts

Post a status or a short thought to your Neocities site from any terminal. Made for
[Termux](https://termux.dev) on Android, so you can update your site from your phone.

```sh
status "making tea"              # set your status
status                           # show it
thought "is ai the new religion?" # post a short thought
thought '$ ls -la'               # a shell one-liner (single quotes keep the $ safe)
thought                          # show the latest five
```

Each post shows a little progress bar: pulling, writing, committing, pushing, uploading.

## How it works

Your site's git repo holds two plain-text files, `status.org` and `thoughts.org`
(newest first, one `- <2026-12-05 Sat 16:20> text` line each). A post adds a line,
commits and pushes, then uploads the small data files your site reads
(`updates.json`, `thoughts.json`) straight to Neocities. Nothing else on the site is
touched, so the computer that normally builds your site just pulls the change next time.

## Set up on Termux

```sh
pkg install git python curl gh
gh auth login && gh auth setup-git          # so git can push to your site repo
gh repo clone you/your-site-repo ~/blog     # the repo with status.org and thoughts.org
git clone https://github.com/Paul-Joshy/neocities-shorts ~/neocities-shorts
~/neocities-shorts/install.sh
nano ~/.config/neocities-shorts/config      # fill in SITE_URL and NEOCITIES_API_KEY
```

Your API key is on your Neocities site's settings page. It stays in the config file on
your phone (readable only by you); it's never sent anywhere except Neocities.

Try it first without pushing or uploading:

```sh
thought --dry-run "hello from my phone"
```

## What your site needs

This was written for a site whose pages read `updates.json` (a `status` object and a
`posts` list) and `thoughts.json` (a list of `{id, time, text}`). If your site works
differently, the two small functions at the bottom of `shorts.py` are the place to adapt.

MIT licensed.
