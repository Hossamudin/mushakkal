#!/usr/bin/env bash
# Mushakkal by Hossamudin Hassan. Works on Linux and on Macs with Apple Silicon.
set -e
cd "$(dirname "$0")"
printf '\n  Mushakkal  -  by Hossamudin Hassan\n  Arabic speech to text with tashkeel. Free, private, on this computer.\n\n'

UV="$(command -v uv || true)"
[ -z "$UV" ] && [ -x "$HOME/.local/bin/uv" ] && UV="$HOME/.local/bin/uv"
if [ -z "$UV" ]; then
  read -r -p "  One free tool is needed: uv, from https://astral.sh. Install it now? (y/n): " ans
  case "$ans" in [Yy]*) ;; *) exit 0 ;; esac
  curl -LsSf https://astral.sh/uv/install.sh | sh
  UV="$HOME/.local/bin/uv"
fi

# check_device.py decides: "cuda" for a suitable NVIDIA card, otherwise "cpu"
EXTRA="$("$UV" run -q --no-project --python 3.12 python check_device.py --extra || true)"
[ "$EXTRA" = cuda ] || EXTRA=cpu

# install only when something changed, so later starts work offline
if ! cmp -s uv.lock ".venv/installed-$EXTRA.lock"; then
  echo "  Installing ($EXTRA), only once..."
  # big downloads drop on slow connections: fewer at once, and try again (finished parts are kept)
  export UV_HTTP_TIMEOUT=60 UV_HTTP_RETRIES=10 UV_CONCURRENT_DOWNLOADS=4
  for try in 1 2 3 4; do
    "$UV" sync --locked --no-dev --extra "$EXTRA" && break
    [ "$try" = 4 ] && { echo "  Could not install. Check the internet connection and free disk space."; exit 1; }
    echo "  The download was interrupted. Trying again ($try of 3)..."; sleep 5
  done
  rm -f .venv/installed-*.lock
  cp uv.lock ".venv/installed-$EXTRA.lock"
fi
if [ "$1" = --install-only ]; then exit 0; fi
exec .venv/bin/python app/server.py "$@"
