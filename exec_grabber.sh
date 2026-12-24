
#!/bin/bash
set -euo pipefail

python3 -m venv .venv

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install \
  requests \
  lxml \
  pytz \
  beautifulsoup4 \
  yt-dlp

.venv/bin/python YouTubeLinkGrabber.py > youtube.m3u8

if ! grep -q '^#EXTM3U' youtube.m3u8; then
    echo "ERRO: playlist M3U inválida"
    exit 1
fi

echo "M3U update complete."
