#!/bin/sh
exec python3 "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")/shorts.py" photo -s "$@"
