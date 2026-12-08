#!/usr/bin/env bash
# Exposition HTTPS du dashboard : agrandit la partition, installe Caddy, publie dist/.
# A lancer sur la VM :  sudo bash deploy/setup_caddy.sh
# Relancer ce script republie aussi un nouveau build du dashboard.
set -euo pipefail

SITE="${SITE:-34-163-231-86.sslip.io}"
OWNER="${SUDO_USER:?Lancer avec sudo depuis ton compte}"
OWNER_HOME="$(getent passwd "$OWNER" | cut -d: -f6)"
REPO="$OWNER_HOME/ITKEYS"
PASSWORD_FILE="$OWNER_HOME/.config/itkeys/dashboard-password"
WEB_ROOT=/var/www/itkeys

[ -s "$PASSWORD_FILE" ] || { echo "Mot de passe introuvable : $PASSWORD_FILE" >&2; exit 1; }
[ -f "$REPO/dashboard/dist/index.html" ] || { echo "Build absent : lancer npm run build dans dashboard/" >&2; exit 1; }

echo "==> Partition racine"
apt-get update -qq
apt-get install -y -qq cloud-guest-utils caddy
# growpart sort en erreur quand il n'y a plus rien a agrandir : ce n'est pas bloquant.
if growpart /dev/sda 1; then resize2fs /dev/sda1; else echo "Partition deja a la taille maximale."; fi
df -h /

echo "==> Publication du dashboard"
mkdir -p "$WEB_ROOT"
rm -rf "${WEB_ROOT:?}"/*
cp -r "$REPO/dashboard/dist/." "$WEB_ROOT/"
chmod -R a+rX "$WEB_ROOT"

echo "==> Configuration de Caddy"
HASH="$(caddy hash-password < "$PASSWORD_FILE")"
case "$HASH" in '$2'*) ;; *) echo "Hash du mot de passe invalide" >&2; exit 1 ;; esac

umask 027
cat > /etc/caddy/Caddyfile <<EOF
$SITE {
	encode gzip

	basicauth {
		omar $HASH
	}

	header {
		Strict-Transport-Security "max-age=31536000"
		X-Content-Type-Options nosniff
		X-Frame-Options DENY
		Referrer-Policy no-referrer
		-Server
	}

	handle /api/* {
		reverse_proxy 127.0.0.1:5001
	}

	handle {
		root * $WEB_ROOT
		try_files {path} /index.html
		header Cache-Control "no-cache"
		file_server
	}
}
EOF
chown root:caddy /etc/caddy/Caddyfile

caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
systemctl enable caddy
systemctl restart caddy
systemctl --no-pager --lines=0 status caddy

echo
echo "Termine. Le site reste inaccessible tant que le port 443 n'est pas ouvert dans GCP."
echo "Adresse : https://$SITE  (identifiant : omar)"
