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
[ "$(uname)" = Darwin ] && ln -sf "$here/ss" "$bin/ss" && ln -sf "$here/cam" "$bin/cam"
[ "$(uname)" = Darwin ] || ln -sf "$here/pm" "$bin/pm"   # note: shadows Android's pm (still at /system/bin/pm)
cfg="$HOME/.config/neocities-shorts/config"
if [ ! -f "$cfg" ]; then
  cat > "$cfg" <<'CFG'
# neocities-shorts settings
SITE_URL=https://yoursite.neocities.org/
NEOCITIES_API_KEY=
CFG
  chmod 600 "$cfg"
  echo "Created $cfg: fill in SITE_URL and NEOCITIES_API_KEY."
fi
echo "Installed: s / status, t / thought, p (selfie) / pm (main camera) (in $bin)"
