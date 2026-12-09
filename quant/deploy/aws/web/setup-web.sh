#!/bin/bash
# One-time setup of the quantmodel website on the EC2 server (run as root).
#   setup-web.sh <hostname>     e.g. 13-201-5-77.sslip.io (a name that resolves to the server's IP)
# nginx serves the static site over HTTPS behind a password (user "owner"; the password is read
# from SSM /quantmodel/web/PASSWORD and never printed). A Let's Encrypt certificate is requested
# for the hostname; if that fails, a self-signed certificate stays in place.
set -euo pipefail
HOST="${1:?hostname}"
HERE="$(cd "$(dirname "$0")" && pwd)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq nginx apache2-utils certbot fail2ban >/dev/null
mkdir -p /etc/nginx/qm /var/www/quantmodel/data /var/www/acme
chown -R quant:quant /var/www/quantmodel

PW=$(aws ssm get-parameter --with-decryption --name /quantmodel/web/PASSWORD --query Parameter.Value --output text)
printf '%s' "$PW" | htpasswd -ciB /etc/nginx/qm/htpasswd owner >/dev/null 2>&1
unset PW
chmod 640 /etc/nginx/qm/htpasswd && chown root:www-data /etc/nginx/qm/htpasswd

cp "$HERE/headers.conf" /etc/nginx/qm/headers.conf
# Tradebook drop zone: nginx (www-data) writes, the quant user reads (setgid group)
install -d -o www-data -g quant -m 2770 /var/lib/quantmodel/upload/trades
install -d -o www-data -g www-data -m 700 /var/lib/quantmodel/upload-tmp
cp "$HERE/nginx-quantmodel.conf" /etc/nginx/sites-available/quantmodel
ln -sf /etc/nginx/sites-available/quantmodel /etc/nginx/sites-enabled/quantmodel
rm -f /etc/nginx/sites-enabled/default

if [ ! -f /etc/nginx/qm/fullchain.pem ]; then       # placeholder so nginx can start
  openssl req -x509 -nodes -newkey rsa:2048 -days 30 -subj "/CN=$HOST" \
    -keyout /etc/nginx/qm/privkey.pem -out /etc/nginx/qm/fullchain.pem 2>/dev/null
fi
[ -f /var/www/quantmodel/index.html ] || echo '<!doctype html><title>quantmodel</title><p>Deploying...</p>' > /var/www/quantmodel/index.html
nginx -t && systemctl enable --now nginx && systemctl reload nginx

cp "$HERE/fail2ban-quantmodel.local" /etc/fail2ban/jail.d/quantmodel.local
systemctl enable --now fail2ban && systemctl restart fail2ban

if certbot certonly --webroot -w /var/www/acme -d "$HOST" --agree-tos --register-unsafely-without-email \
     --non-interactive --quiet; then
  ln -sf "/etc/letsencrypt/live/$HOST/fullchain.pem" /etc/nginx/qm/fullchain.pem
  ln -sf "/etc/letsencrypt/live/$HOST/privkey.pem" /etc/nginx/qm/privkey.pem
  mkdir -p /etc/letsencrypt/renewal-hooks/deploy
  printf '#!/bin/sh\nsystemctl reload nginx\n' > /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh
  chmod 755 /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh
  nginx -t && systemctl reload nginx
  echo "CERT=letsencrypt"
else
  echo "CERT=self-signed (Let's Encrypt failed; the browser will warn once)"
fi
