#!/bin/bash
# Puts SaralPay on a Linux server with HTTPS. Needs Docker, and a domain that already points at the server.
# The first run asks a few questions. Run it again after "git pull" to update: it backs up first.
set -euo pipefail
cd "$(dirname "$0")"
umask 077  # .env has passwords

stop() { echo "$1" >&2; exit 1; }
docker compose version > /dev/null 2>&1 || stop "Install Docker first: https://docs.docker.com/engine/install/"

build() {
  docker build --file Containerfile --tag saralpay:local .. || stop "The build failed. See the messages above."
}

if [[ ! -f .env ]]; then
  read -rp "Domain, such as payroll.example.com: " domain
  [[ $domain =~ ^[A-Za-z0-9.-]+$ ]] || stop "Enter only the domain, without https://"
  echo "Invitations, password links and sign-in codes are sent from a mailbox."
  echo "For Gmail, make an app password at https://myaccount.google.com/apppasswords"
  read -rp "Email address to send from: " sender
  [[ $sender =~ ^[^@[:space:]\']+@[^@[:space:]\']+\.[^@[:space:]\']+$ ]] || stop "That is not an email address."
  read -rp "Mail server (press Enter for smtp.gmail.com): " server
  server=${server:-smtp.gmail.com}
  [[ $server =~ ^[A-Za-z0-9.-]+$ ]] || stop "Enter a mail server, such as smtp.example.com."
  read -rp "Port, 587 or 465 (press Enter for 587): " port
  port=${port:-587}
  [[ $port == 587 || $port == 465 ]] || stop "The port must be 587 or 465."
  read -rp "Login (press Enter for $sender): " login
  login=${login:-$sender}
  read -rsp "Password or app password (hidden): " password
  echo
  [[ $server == smtp.gmail.com ]] && password=${password// /}  # Google shows it in groups of four
  [[ -n $password && $login$password != *\'* ]] || stop "The login and password cannot be empty or contain a single quote."

  build
  echo "Sending a test email to $sender..."
  printf '%s\0' "$server" "$port" "$login" "$password" "$sender" |
    docker run --rm --interactive --entrypoint python3 saralpay:local -c '
import json, sys
names = ["server", "port", "login", "password", "sender"]
values = dict(zip(names, sys.stdin.read().split("\0")))
print(json.dumps({**values, "to": values["sender"]}))' |
    docker run --rm --interactive saralpay:local env/bin/python apps/saralpay/saralpay/mail_check.py ||
    stop "Nothing was saved. Check the details and run this again."

  random() { head -c 18 /dev/urandom | base64 | tr '+/' 'xy'; }
  # Single quotes stop Docker from reading a $ in the password as a variable
  cat > .env.new <<END
COMPOSE_FILE=compose.yaml:compose.server.yaml
DOMAIN=$domain
SITE_URL=https://$domain
SAMPLE_DATA=0
BACKUP_DIR=./backups
DB_ROOT_PASSWORD=$(random)
ADMIN_PASSWORD=$(random)
MAIL_SERVER=$server
MAIL_PORT=$port
MAIL_LOGIN='$login'
MAIL_PASS='$password'
MAIL_FROM=$sender
END
  mv .env.new .env
  mkdir -p backups && chown 1000:1000 backups  # the app's user inside Docker
else
  if [[ -n $(docker compose ps --quiet --status running backup) ]]; then
    docker compose exec -T backup saralpay-backup now || stop "The backup failed, so nothing was updated."
  fi
  build
fi

docker compose up --detach --wait --wait-timeout 600 || stop "SaralPay did not start. See: docker compose logs setup web caddy"
address=$(sed -n 's/^SITE_URL=//p' .env)
echo "SaralPay is running at $address"
echo "Sign in as Administrator with ADMIN_PASSWORD from deploy/.env, then invite yourself on the People page."
