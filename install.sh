#!/usr/bin/env bash
# Ubuntu 24.04, fresh install from this checkout.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
[[ $EUID == 0 ]] || { echo "Use sudo bash install.sh"; exit 1; }
mode=${1:-install}
case "$mode" in
  install|--resume) test -t 0 || { echo "Interactive terminal required"; exit 1; } ;;
  --prepare-only) ;;
  *) echo "Use install.sh [--prepare-only|--resume]"; exit 1 ;;
esac
root=/opt/splus
app=$root/a_souroushManager
unit=/etc/systemd/system/splus.service
src=$(cd "$(dirname "$0")" && pwd)
umask 077
if [[ $mode != --resume ]]; then
  if [[ -e "$root" || -L "$root" || -e "$unit" || -L "$unit" ]] || id splus &>/dev/null; then
    echo "Existing installation. No files replaced. See SERVER.md."; exit 1
  fi
  test -d /run/systemd/system
  test -f "$src/a_souroushManager/bot/arena.py"
  if ! dpkg-query -W -f='${Status}\n' python3-venv 2>/dev/null | grep -q 'install ok installed'; then
    apt-get update
    apt-get install -y python3-venv ca-certificates
  fi
  useradd --system --user-group --home-dir "$root" --shell /usr/sbin/nologin splus
  install -d -m 750 -o splus -g splus "$root"
  python3 - "$src" "$root" <<'PY'
from pathlib import Path
import sys
src,dest=map(Path,sys.argv[1:])
files=[src/'requirements.txt',src/'a_souroushManager/config.example.ini']
for directory in ['a_souroushManager','splusthon','tests']:
    files.extend((src/directory).rglob('*.py'))
for path in files:
    if path.is_symlink() or not path.resolve().is_relative_to(src):
        raise SystemExit('Unsafe source path')
    target=dest/path.relative_to(src)
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as f:
        f.write(path.read_bytes())
PY
  chown -R splus:splus "$root"
else
  [[ -f "$app/main.py" && -f "$root/requirements.txt" ]] || exit 1
  if systemctl is-active --quiet splus; then echo "Service already running"; exit 1; fi
fi
cd "$root"
run() { runuser -u splus -- env HOME="$root" "$@"; }
run python3 -m venv .venv
py=$root/.venv/bin/python
run "$py" -m pip install -r requirements.txt
run "$py" -m unittest discover tests
cd "$app"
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
if [[ ! -s Bot.Arno || ! -f config.ini || $mode == --prepare-only ]]; then
  run "$py" -c "$(cat <<'PY'
import configparser
import re
import sys
import tempfile
from pathlib import Path

def phone_number(value):
    value = value.strip().replace(' ', '').replace('-', '').removeprefix('+')
    if re.fullmatch(r'0?9[0-9]{9}', value):
        value = '98' + value[-10:]
    return value

def ask(label, pattern, normalize=str.strip):
    while True:
        value = normalize(input(label + ': '))
        if re.fullmatch(pattern, value):
            return value
        print('Invalid number. Use English digits.')

def configure(path, phone, admin):
    config = configparser.ConfigParser(interpolation=None)
    with open('config.example.ini',encoding='utf-8-sig') as source:
        config.read_file(source)
    config['bot'].update(phone=phone,admin=admin,developer_id='')
    config['panel']['host']='127.0.0.1'
    with path.open('x',encoding='utf-8') as out:
        config.write(out)

def repair(path):
    config = configparser.ConfigParser(interpolation=None)
    config.read(path,encoding='utf-8-sig')
    old = config.get('bot','phone',fallback='')
    if not re.fullmatch(r'0?9[0-9]{9}',old):
        return
    config['bot']['phone'] = phone_number(old)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as out:
        config.write(out)
    Path(out.name).replace(path)
    print('Saved Iranian mobile number normalized to 98 format.')

if sys.argv[1] == '--prepare-only':
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/'config.ini'
        configure(path,phone_number('09120000000'),'123456')
        check = configparser.ConfigParser(interpolation=None)
        check.read(path,encoding='utf-8')
        assert check['bot']['phone'] == '989120000000'
        assert check['bot']['admin'] == '123456'
        assert check['panel']['host'] == '127.0.0.1'
        legacy = Path(temp)/'legacy.ini'
        configure(legacy,'9120000000','123456')
        repair(legacy)
        repair(legacy)
        assert legacy.read_text() == path.read_text()
        assert phone_number('989120000000') == '989120000000'
        print('Configuration smoke test passed')
elif Path('config.ini').is_file():
    repair(Path('config.ini'))
else:
    phone = ask('Bot phone (09..., 9... or 989...)',r'[1-9][0-9]{7,14}',phone_number)
    admin = ask('Main admin numeric user ID (separate account)',r'[1-9][0-9]*')
    configure(Path('config.ini'),phone,admin)
PY
)" "$mode"
fi
if [[ $mode == --prepare-only ]]; then
  echo "Ready for sudo bash install.sh --resume"
  exit 0
fi
run "$py" -u main.py --login-only
test -s Bot.Arno
systemctl enable --now splus.service
sleep 3
systemctl is-active splus.service
echo 'Check logs: sudo journalctl -u splus -n 40'
