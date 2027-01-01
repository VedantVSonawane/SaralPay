#!/bin/bash
# One image, several jobs: setup, web, proxy, worker, scheduler, realtime, backup.
set -euo pipefail
cd /home/frappe/frappe-bench

if [[ $1 == setup ]]; then
  cp apps.txt sites/apps.txt
  [[ -s sites/common_site_config.json ]] || echo "{}" > sites/common_site_config.json
  rm -rf sites/assets && ln -s /home/frappe/frappe-bench/assets sites/assets
  bench set-config -g db_host db
  bench set-config -gp db_port 3306
  bench set-config -g redis_cache redis://redis-cache:6379
  bench set-config -g redis_queue redis://redis-queue:6379
  bench set-config -g redis_socketio redis://redis-queue:6379
  bench set-config -gp socketio_port 9000
  bench set-config -g host_name "$SITE_URL"  # used in the links that emails contain
  python3 - <<'PY'
import json, os
path = "sites/common_site_config.json"
config = json.load(open(path))
login = os.environ.get("MAIL_LOGIN", "")
config.update(
    mail_server=os.environ["MAIL_SERVER"],
    mail_port=int(os.environ["MAIL_PORT"]),
    mail_login=login,
    mail_password=os.environ.get("MAIL_PASS", ""),
    auto_email_id=os.environ.get("MAIL_FROM") or login,
    email_sender_name="SaralPay",
    always_use_account_email_id_as_sender=1,
    always_use_account_name_as_sender_name=1,
    use_tls=int(os.environ["MAIL_PORT"] == "587"),
    use_ssl=int(os.environ["MAIL_PORT"] == "465"),
    disable_mail_smtp_authentication=int(not login),
)
json.dump(config, open(path, "w"), indent=1)
PY
  # The marker is written once the first setup has finished. After that, never recreate the site.
  if [[ -f sites/payroll/.set-up ]]; then
    bench --site payroll migrate
  else
    bench new-site payroll --force --mariadb-user-host-login-scope='%' \
      --db-root-username root --db-root-password "$DB_ROOT_PASSWORD" \
      --admin-password "$ADMIN_PASSWORD" --install-app saralpay --set-default
    bench --site payroll enable-scheduler
    [[ ${SAMPLE_DATA:-0} == 1 ]] && bench --site payroll execute saralpay.sample_data.load
    touch sites/payroll/.set-up
  fi
  echo "SaralPay is set up"
  exit 0
fi

case $1 in
  web)
    exec env/bin/gunicorn --chdir=sites --bind=0.0.0.0:8000 --workers=2 --threads=4 \
      --worker-class=gthread --worker-tmp-dir=/dev/shm --timeout=120 --preload \
      --forwarded-allow-ips='*' frappe.app:application ;;  # only our own proxy can reach this port
  proxy) exec nginx-entrypoint.sh ;;
  worker) exec bench worker --queue short,default,long ;;
  scheduler) exec bench schedule ;;
  backup) shift; exec saralpay-backup "$@" ;;
  realtime) exec node apps/frappe/socketio.js ;;
  *) exec "$@" ;;
esac
