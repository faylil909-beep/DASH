#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! command -v node >/dev/null 2>&1; then
  echo 'Install Node.js 22 or newer from https://nodejs.org first.'
  read -r -p 'Press Enter to close.'
  exit 1
fi
(sleep 1; open http://localhost:3000) &
exec node server.js
