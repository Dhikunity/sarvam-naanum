#!/bin/sh
# Starts Naanum. Hosts usually attach the disk as root, so it is handed over first and the app then
# runs as an ordinary user. Exactly one worker: live rooms and spending limits are kept in its memory.
set -e
run="uvicorn --factory naanum.web.app:production --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-proxy-headers --no-access-log"
mkdir -p "$DATA_DIR"
if [ "$(id -u)" = 0 ]; then
  chown -R naanum: "$DATA_DIR"
  chmod 700 "$DATA_DIR"
  exec setpriv --reuid=naanum --regid=naanum --init-groups $run
fi
exec $run
