#!/bin/sh
# f: a food photo (main camera) with a 🍜 sticker; words after it are the caption
exec python3 "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")/shorts.py" photo --food -m "$@"
