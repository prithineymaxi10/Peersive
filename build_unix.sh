#!/usr/bin/env bash
# Builds the Peersive program for Linux or macOS:  ./build_unix.sh      Result: dist/Peersive
# Linux also needs Tk for the splash:  sudo apt install python3-tk   (without it the program is built without the splash)
set -e
cd "$(dirname "$0")"
[ -d .venv-build ] || python3 -m venv .venv-build
. .venv-build/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt -r requirements-build.txt
pyinstaller --noconfirm --clean peersive.spec
echo; echo "Done: $(pwd)/dist/Peersive"
