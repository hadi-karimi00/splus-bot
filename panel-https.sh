#!/usr/bin/env bash
# Ubuntu 22.04+ with systemd. Expose only HTTPS, never the loopback backend.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
[[ $EUID -eq 0 ]] || { echo "Use sudo bash panel-https.sh"; exit 1; }
app=/opt/splus/a_souroushManager
base=/opt/splus-https
site=/etc/nginx/conf.d/splus-https.conf
web=/var/www/splus-acme
cert=/etc/letsencrypt/live/splus-panel
systemctl is-active --quiet splus || { echo 'Start splus first'; exit 1; }
cd /

python3 -I - <<'PY'
import configparser
c=configparser.ConfigParser(interpolation=None)
c.read('/opt/splus/a_souroushManager/config.ini')
if c.get('panel','host',fallback='127.0.0.1')!='127.0.0.1' or c.getint('panel','port',fallback=8080)!=8080:
    raise SystemExit('Expected panel on 127.0.0.1:8080')
if c.get('panel','password',fallback='').strip():
    raise SystemExit('Clear panel.password in config.ini first to allow automatic password rotation.')
PY
if [[ -f "$site" ]] && ! grep -qx '# managed by splus-https' "$site"; then
  echo "Existing configuration at $site. Nothing changed."; exit 1
fi
if ss -H -ltnp '( sport = :80 or sport = :8443 )' | grep -v nginx | grep -q .; then
  echo 'Port 80 or 8443 is occupied by a different web server. No service stopped.'; exit 1
fi
if ! grep -qs 'listen 8443 ssl;' "$site" && [[ -n $(ss -H -ltn 'sport = :8443') ]]; then
  echo 'Port 8443 already in use. Configure the existing proxy separately.'; exit 1
fi
# Move an existing managed site without touching other virtual hosts or certificates.
if grep -qs 'listen 443 ssl;' "$site"; then
  ip=$(awk '/^[[:space:]]*server_name / { sub(/;$/, "", $2); print $2; exit }' "$site")
  install -d -m 755 "$base"
  cp "$site" "$base/nginx.previous"
  sed -e 's/listen 443 ssl;/listen 8443 ssl;/' \
      -e 's|https://\([^/]*\)\$request_uri|https://\1:8443$request_uri|' \
      -e 's/Host \$host;/Host $host:8443;/' "$site" > "$site.new"
  mv "$site.new" "$site"
  if ! nginx -t || ! systemctl reload nginx; then
    cp "$base/nginx.previous" "$site"
    echo "Migration failed. Previous configuration restored."
    exit 1
  fi
  if command -v ufw >/dev/null && LC_ALL=C ufw status | grep -q '^Status: active'; then
    ufw allow 8443/tcp
  fi
  sleep 2
  curl -fsS --noproxy '*' --connect-to "$ip:8443:127.0.0.1:8443" --max-time 10 "https://$ip:8443/login" >/dev/null
  echo "Panel URL: https://$ip:8443/login (password unchanged)"
  exit 0
fi
apt-get update
apt-get install -y ca-certificates curl python3-venv
curl -fsS --max-time 8 http://127.0.0.1:8080/login >/dev/null
ip=${1:-}
if [[ -z "$ip" ]]; then
  ip=$(python3 -I - <<'PY'
import ipaddress, subprocess
out = subprocess.check_output(['hostname','-I'],text=True)
addresses = set()
for value in out.split():
    try:
        addr = ipaddress.IPv4Address(value)
    except ValueError:
        continue
    if addr.is_global and not addr.is_multicast and not addr.is_reserved:
        addresses.add(str(addr))
if len(addresses)==1:
    print(addresses.pop())
PY
  ) || ip=''
fi
if [[ -z "$ip" ]]; then
  read -rp 'Enter the public IPv4 of this VPS (from hosting dashboard): ' ip
fi
python3 -I - "$ip" <<'PY'
import ipaddress,sys
ip=ipaddress.IPv4Address(sys.argv[1])
if not ip.is_global or ip.is_multicast or ip.is_reserved:raise SystemExit('Public IPv4 required')
PY
echo "Panel URL: https://$ip:8443/login"
echo 'Check this public IPv4. Ports TCP 80 and 8443 must be reachable.'
echo "This will install Nginx, restart splus and rotate the panel password."
echo "Read the Let's Encrypt subscriber agreement at https://letsencrypt.org/repository/"
read -rp 'To accept those terms and continue, type YES: ' answer
[[ $answer == YES ]] || exit 1
apt-get install -y nginx
install -d -m 755 "$base" "$web/.well-known/acme-challenge"
python3 -m venv "$base/venv"
bot=$base/venv/bin/certbot
"$base/venv/bin/python" -m pip install -q 'certbot>=5.4,<6'
if command -v ufw >/dev/null && LC_ALL=C ufw status | grep -q '^Status: active'; then
  ufw allow 80/tcp
  ufw allow 8443/tcp
fi
write_site() {
  local template=$1
  sed "s/@IP@/$ip/g" "$template" > "$site.new"
  if [[ -f "$site" ]]; then cp "$site" "$base/nginx.previous"; fi
  mv "$site.new" "$site"
  if ! nginx -t; then
    if [[ -f "$base/nginx.previous" ]]; then cp "$base/nginx.previous" "$site"; else mv "$site" "$base/bad.conf"; fi
    exit 1
  fi
  systemctl enable --now nginx
  systemctl reload nginx
}
cat > "$base/http" <<'HTTP'
# managed by splus-https
server {
    listen 80;
    server_name @IP@;
    location ^~ /.well-known/acme-challenge/ { root /var/www/splus-acme; }
    location / { return 301 https://@IP@:8443$request_uri; }
}
HTTP
if [[ ! -f "$site" ]] || ! grep -Fq "server_name $ip;" "$site"; then
  write_site "$base/http"
fi
"$bot" certonly --non-interactive --agree-tos --register-unsafely-without-email \
  --server https://acme-v02.api.letsencrypt.org/directory --required-profile shortlived \
  --webroot -w "$web" --cert-name splus-panel --ip-address "$ip" --keep-until-expiring
test -s "$cert/fullchain.pem"
cat >/etc/systemd/system/splus-cert.service <<'UNIT'
[Unit]
Description=Renew Splus panel IP certificate
After=network-online.target nginx.service
[Service]
Type=oneshot
ExecStart=/opt/splus-https/venv/bin/certbot renew --cert-name splus-panel --quiet --deploy-hook "systemctl reload nginx"
UNIT
cat >/etc/systemd/system/splus-cert.timer <<'UNIT'
[Unit]
Description=Check Splus TLS certificate twice daily
[Timer]
OnCalendar=*-*-* 00,12:00:00
RandomizedDelaySec=15min
Persistent=true
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now splus-cert.timer
# Generate the password as the service user, without printing it to system logs.
cd "$app"
runuser -u splus -- python3 - <<'PY'
import os,secrets,tempfile
with tempfile.NamedTemporaryFile(mode='w',dir='.',delete=False) as f:
    f.write(secrets.token_urlsafe(24))
os.replace(f.name,'panel.txt')
PY
cd /
systemctl restart splus
for i in {1..60}; do
  if curl -fs --max-time 2 http://127.0.0.1:8080/login >/dev/null; then break; fi
  sleep 2
done
curl -fsS --max-time 5 http://127.0.0.1:8080/login >/dev/null
cp "$base/http" "$base/https"
cat >> "$base/https" <<'TLS'
limit_req_zone $binary_remote_addr zone=splus_login:1m rate=5r/m;
server {
    listen 8443 ssl;
    server_name @IP@;
    ssl_certificate /etc/letsencrypt/live/splus-panel/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/splus-panel/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    access_log off;
    if ($host != "@IP@") { return 403; }
    add_header X-Frame-Options DENY always;
    add_header X-Content-Type-Options nosniff always;
    add_header Referrer-Policy no-referrer always;
    add_header Cache-Control no-store always;
    proxy_set_header Host $host:8443;
    proxy_set_header X-Forwarded-Proto https;
    proxy_cookie_flags ~ secure httponly samesite=strict;
    location ~ ^/([^/]+/)?login$ {
        limit_req zone=splus_login burst=8 nodelay;
        limit_req_status 429;
        proxy_pass http://127.0.0.1:8080;
    }
    location / { proxy_pass http://127.0.0.1:8080; }
}
TLS
version=$(nginx -v 2>&1 | sed 's/.*nginx\///;s/ .*//')
if dpkg --compare-versions "$version" lt 1.19.3; then
  sed -i 's|proxy_cookie_flags ~ secure httponly samesite=strict;|proxy_cookie_path / "/; Secure";|' "$base/https"
fi
write_site "$base/https"
sleep 2
curl -fsS --noproxy '*' --connect-to "$ip:8443:127.0.0.1:8443" --max-time 10 "https://$ip:8443/login" >/dev/null
echo "Panel URL: https://$ip:8443/login"
printf 'New panel password: '
cat "$app/panel.txt"
printf '\n'
