#!/bin/bash
# One image, several jobs: setup, web, proxy, worker, scheduler, realtime.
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
  # The marker is written once the first setup has finished. After that, never recreate the site.
  if [[ -f sites/payroll/.set-up ]]; then
    bench --site payroll migrate
  else
    bench new-site payroll --force --mariadb-user-host-login-scope='%' \
      --db-root-username root --db-root-password "$DB_ROOT_PASSWORD" \
      --admin-password "$ADMIN_PASSWORD" --install-app saralpay --set-default
    bench --site payroll enable-scheduler
    touch sites/payroll/.set-up
  fi
  [[ ${LOAD_DEMO:-0} == 1 ]] && bench --site payroll execute saralpay.demo.load
  echo "SaralPay is set up"
  exit 0
fi

case $1 in
  web)
    exec env/bin/gunicorn --chdir=sites --bind=0.0.0.0:8000 --workers=2 --threads=4 \
      --worker-class=gthread --worker-tmp-dir=/dev/shm --timeout=120 --preload frappe.app:application ;;
  proxy) exec nginx-entrypoint.sh ;;
  worker) exec bench worker --queue short,default,long ;;
  scheduler) exec bench schedule ;;
  realtime) exec node apps/frappe/socketio.js ;;
  *) exec "$@" ;;
esac
