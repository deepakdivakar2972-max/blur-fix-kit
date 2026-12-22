#!/bin/bash
# Run once per Mac. Needs ffmpeg (brew install ffmpeg) and Apple's command line tools (xcode-select --install).
set -e
cd "$(dirname "$0")"; H="${BLURFIX_HOME:-$HOME/.blurfix}"; mkdir -p "$H"
command -v ffmpeg >/dev/null || { echo "Install ffmpeg first: brew install ffmpeg"; exit 1; }
command -v swiftc >/dev/null || { echo "Install Apple tools first: xcode-select --install"; exit 1; }
[ -x "$H/v/bin/python" ] || { python3 -m venv "$H/v"; "$H/v/bin/pip" install "opencv-python-headless<5" numpy; }
swiftc -O person_mask.swift -o "$H/person_mask" 2>/dev/null || { echo "Could not build person_mask"; exit 1; }
echo "Ready."
