#!/usr/bin/env bash
# Ubuntu 24.04, fresh install. Usage: sudo bash install.sh [splus-3.4.zip]
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
[[ $EUID == 0 && -t 0 ]] || { echo "Use sudo bash install.sh from an interactive terminal."; exit 1; }
root=/opt/splus
app=$root/a_souroushManager
unit=/etc/systemd/system/splus.service
src=$(cd "$(dirname "$0")" && pwd)
if [[ -e "$root" || -L "$root" || -e "$unit" || -L "$unit" ]] || id splus &>/dev/null; then
  echo "Existing install, account or service detected. No data overwritten."; exit 1
fi
if [[ $# == 1 && -f "$1" ]]; then
  archive=$(realpath "$1")
elif [[ $# == 0 && -f "$src/a_souroushManager/bot/gear.py" ]]; then
  archive=''
else
  echo "Provide the release: sudo bash install.sh /path/to/splus-3.4.zip"; exit 1
fi
test -d /run/systemd/system || { echo "systemd required"; exit 1; }
apt-get update
apt-get install -y python3-venv ca-certificates
umask 077
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
python3 - "$src" "$archive" "$stage" <<'PY'
import pathlib, sys, zipfile
base, archive, dest = sys.argv[1:]
base, dest = pathlib.Path(base), pathlib.Path(dest)
def selected(p):
    return str(p) in ('a_souroushManager/config.example.ini','requirements.txt') or (
        p.suffix == '.py' and p.parts[0] in ('a_souroushManager','splusthon','tests'))
def save(p, data):
    if p.is_absolute() or '..' in p.parts:
        raise ValueError(p)
    out = dest/p
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('xb') as f:
        f.write(data)
if archive:
    with zipfile.ZipFile(archive) as z:
        if sum(i.file_size for i in z.infolist()) > 100_000_000:
            raise SystemExit('Unexpected archive size')
        for i in z.infolist():
            if not i.is_dir() and i.filename.startswith('splus/'):
                p = pathlib.PurePosixPath(i.filename[6:])
                if selected(p):
                    save(p,z.read(i))
else:
    for f in base.rglob('*'):
        if f.is_file() and not f.is_symlink() and selected(f.relative_to(base)):
            save(f.relative_to(base),f.read_bytes())
for name in ['a_souroushManager/main.py','a_souroushManager/bot/gear.py','a_souroushManager/bot/arena.py',
             'a_souroushManager/config.example.ini','tests/test_bot.py','splusthon/splusthon/__init__.py','requirements.txt']:
    if not (dest/name).is_file():
        raise SystemExit('Missing '+name)
PY
useradd --system --user-group --home-dir "$root" --shell /usr/sbin/nologin splus
install -d -m 750 -o splus -g splus "$root"
cp -R "$stage/." "$root/"
chown -R splus:splus "$root"
cd "$root"
run() { runuser -u splus -- env HOME="$root" "$@"; }
run python3 -m venv .venv
py=$root/.venv/bin/python
run "$py" -m pip install -r requirements.txt
run "$py" -m unittest discover tests
cd "$app"
read -rp 'Bot phone (country code and digits): ' phone
read -rp 'Main admin numeric user ID (separate account): ' admin
[[ $phone =~ ^[0-9]{8,15}$ && $admin =~ ^[1-9][0-9]*$ ]] || { echo "Invalid number"; exit 1; }
run "$py" - "$phone" "$admin" <<'PY'
import configparser,sys
c=configparser.ConfigParser(interpolation=False)
c.read('config.example.ini',encoding='utf-8-sig')
c['bot'].update(phone=sys.argv[1],admin=sys.argv[2],developer_id='')
c['panel']['host']='127.0.0.1'
with open('config.ini','x',encoding='utf-8') as f:
    c.write(f)
PY
cat > "$unit" <<'UNIT'
[Unit]
Description=Soroush Plus group manager
Wants=network-online.target
After=network-online.target
[Service]
User=splus
WorkingDirectory=/opt/splus/a_souroushManager
ExecStart=/opt/splus/.venv/bin/python -u main.py
Restart=on-failure
RestartSec=10
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths=/opt/splus/a_souroushManager
[Install]
WantedBy=multi-user.target
UNIT
chmod 644 "$unit"
systemctl daemon-reload
echo 'Complete login. Once the bot is online press Ctrl+C once to switch to systemd.'
trap ':' INT
run "$py" -u main.py || true
trap - INT
[[ -s Bot.Arno ]] || { echo 'Session not saved. See SERVER.md for recovery.'; exit 1; }
systemctl enable --now splus.service
sleep 3
systemctl is-active splus.service
echo 'Check logs: sudo journalctl -u splus -n 40'
