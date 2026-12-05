#!/bin/sh
# Put `status` and `thought` on your PATH and create a config to fill in.
set -e
here=$(cd "$(dirname "$0")" && pwd)
bin=${PREFIX:-$HOME/.local}/bin
mkdir -p "$bin" "$HOME/.config/neocities-shorts"
ln -sf "$here/status" "$bin/status"
ln -sf "$here/thought" "$bin/thought"
ln -sf "$here/thought" "$bin/t"
ln -sf "$here/status" "$bin/s"
ln -sf "$here/p" "$bin/p"
ln -sf "$here/v" "$bin/v"
ln -sf "$here/f" "$bin/f"
ln -sf "$here/o" "$bin/o"
if [ "$(uname)" = Darwin ]; then ln -sf "$here/ss" "$bin/ss"   # grabs the screen
else   # phone: posts the screenshot you took. Termux has its own ss (iproute2), so ours goes in
       # ~/.local/bin, which must come before $PREFIX/bin in PATH; theirs stays as it was
  [ -L "$bin/ss" ] && [ "$(readlink "$bin/ss")" = "$here/ss" ] && rm "$bin/ss"
  mkdir -p "$HOME/.local/bin" && ln -sf "$here/ss" "$HOME/.local/bin/ss"
fi
[ "$(uname)" = Darwin ] && ln -sf "$here/cam" "$bin/cam"
[ "$(uname)" = Darwin ] || ln -sf "$here/pm" "$bin/pm"   # note: shadows Android's pm (still at /system/bin/pm)
cfg="$HOME/.config/neocities-shorts/config"
if [ ! -f "$cfg" ]; then
  cat > "$cfg" <<'CFG'
# neocities-shorts settings
SITE_URL=https://yoursite.neocities.org/
NEOCITIES_API_KEY=
# for v (voice notes), from archive.org/account/s3.php
IA_ACCESS=
IA_SECRET=
IA_PREFIX=yourname-voice
CFG
  chmod 600 "$cfg"
  echo "Created $cfg: fill in SITE_URL and NEOCITIES_API_KEY."
fi
echo "Installed: s / status, t / thought, v (voice), f (food), o (outfit), p (selfie) / pm (main camera) (in $bin)"
