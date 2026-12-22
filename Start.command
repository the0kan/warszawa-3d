#!/bin/zsh
set -e
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v node > /dev/null 2>&1; then
  echo 'Zainstaluj Node.js LTS · Install Node.js LTS — https://nodejs.org'
  read 'answer?Enter'
  exit 1
fi
if [[ ! -f dist/index.html ]]; then
  echo 'Pierwsze uruchomienie · Building the atlas for the first time'
  npm ci
  npm run build
fi
echo 'Warszawa · Atlas 3D     Ctrl+C — Zatrzymaj serwer / Stop server'
exec node serve.mjs --open
