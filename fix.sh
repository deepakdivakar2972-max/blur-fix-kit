#!/bin/bash
H="${BLURFIX_HOME:-$HOME/.blurfix}"; [ -x "$H/person_mask" ] || { echo "Run ./setup.sh first"; exit 1; }
exec "$H/v/bin/python" "$(dirname "$0")/fix.py" "$@"
