#!/usr/bin/env bash
# Run only in your personal Codespace, never in a public CI log.
set -euo pipefail
umask 077
if [[ ${CODESPACES:-} != true || -z ${CODESPACE_NAME:-} || ! -t 0 || ! -t 1 || -n ${GITHUB_ACTIONS:-} ]]; then
  echo "Use an interactive GitHub Codespaces terminal."
  exit 1
fi
root=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
python3 -m venv venv
venv/bin/python -m pip install -q -r "$root/requirements.txt"
cp "$root/a_souroushManager/config.example.ini" config.ini
cat > launch.py <<'PY'
import os
import signal
import sys
import secrets
import getpass
import configparser

admin=input("Separate main admin numeric Soroush user ID: ").strip()
if not admin.isdecimal() or not int(admin):
    sys.exit("Invalid admin ID")
cfg=configparser.ConfigParser(interpolation=None)
cfg.read("config.ini",encoding="utf-8-sig")
cfg["bot"].update(admin=admin,developer_id="",phone="")
cfg["panel"].update(host="127.0.0.1",port="8080",enabled="yes",password=secrets.token_urlsafe(18))
with open("config.ini","w",encoding="utf-8") as f:
    cfg.write(f)

from bot import app, panel
start_panel=panel.start
async def temporary_panel(host,port,password,api):
    runner=await start_panel(host,port,password,api)
    domain=os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN","app.github.dev")
    print("Private panel: https://%s-%s.%s/" % (os.environ["CODESPACE_NAME"],port,domain))
    print("Temporary password:",password)
    print("Keep port 8080 private. Ctrl+C to stop. Max runtime after login: 30 minutes.")
    return runner
panel.start=temporary_panel
app.input=getpass.getpass
signal.signal(signal.SIGTERM,lambda *_:sys.exit(0))
try:
    if app.main(login_only=True)==-1:
        sys.exit("Login failed")
    signal.signal(signal.SIGALRM,lambda *_:sys.exit(0))
    signal.alarm(1800)
    if app.main()==-1:
        sys.exit("Startup failed")
except KeyboardInterrupt:
    pass
PY
PYTHONPATH="$root/a_souroushManager:$root/splusthon" venv/bin/python -u launch.py
