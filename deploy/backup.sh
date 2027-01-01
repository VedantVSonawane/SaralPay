#!/bin/bash
# backup.sh loop          back up once a day, for as long as it runs
# backup.sh now           back up once
# backup.sh test          restore the newest backup into a spare database, check it, then drop it
# backup.sh restore NAME  replace the live data with a backup. NAME is such as 20270101_162020-payroll
#
# /backups/data has the databases. /backups/keys has each one's key, which unlocks bank, PAN and Aadhaar numbers.
set -euo pipefail
cd /home/frappe/frappe-bench
site=sites/payroll
keep_days=${BACKUP_KEEP_DAYS:-14}

newest() { find /backups/data -name '*-database.sql.gz' -printf '%f\n' 2>/dev/null | sort | tail -1; }

back_up() {
  local work=/backups/.unfinished file
  mkdir -p /backups/data /backups/keys
  rm -rf "$work" && mkdir "$work"
  bench --site payroll backup --backup-path "$work" > /dev/null
  file=$(find "$work" -name '*-database.sql.gz')
  gzip --test "$file"  # never keep a damaged file
  mv "$work"/*-site_config_backup.json /backups/keys/
  mv "$file" /backups/data/
  rm -rf "$work"
  date +%s > $site/.last-backup  # the dashboard warns the admin when this is old
  echo "Backed up: $(basename "$file")"
  # Delete old backups, but always keep the newest three
  find /backups/data -name '*-database.sql.gz' -printf '%f\n' | sort | head -n -3 | while read -r old; do
    if [[ -n $(find "/backups/data/$old" -mtime "+$keep_days") ]]; then
      rm -f "/backups/data/$old" "/backups/keys/${old%-database.sql.gz}-site_config_backup.json"
    fi
  done
}

sql() { MYSQL_PWD=$DB_ROOT_PASSWORD mariadb --host=db --user=root --batch --skip-column-names "$@"; }

test_restore() {
  local file name spare live started=$SECONDS
  file=$(newest)
  [[ -n $file ]] || { echo "There is no backup to test"; exit 1; }
  name=${file%-database.sql.gz}
  spare=restore_test_$(date +%s)
  live=$(python3 -c "import json; print(json.load(open('$site/site_config.json'))['db_name'])")
  trap "sql --execute 'drop database if exists $spare'" EXIT
  sql --execute "create database $spare character set utf8mb4 collate utf8mb4_unicode_ci"
  zcat "/backups/data/$file" | sql "$spare"
  echo "Restored $file into a spare database in $((SECONDS - started)) seconds"
  echo "Rows in the backup and in the live database (live can differ if people have worked since):"
  for table in "tabUser" "tabSaralPay Employee" "tabSaralPay Pay Run" "tabSaralPay Pay Entry" "tabVersion"; do
    echo "  $table: $(sql "$spare" --execute "select count(*) from \`$table\`")" \
      "and $(sql "$live" --execute "select count(*) from \`$table\`")"
  done
  [[ $(sql "$spare" --execute "select count(*) from tabUser") -gt 0 ]] || { echo "The backup has no users"; exit 1; }
  sql "$spare" --execute "select password from __Auth where encrypted = 1" |
    env/bin/python -c "
import json, sys
from cryptography.fernet import Fernet
key = Fernet(json.load(open(sys.argv[1]))['encryption_key'].encode())
count = sum(bool(key.decrypt(line.strip().encode())) for line in sys.stdin)
print(f'The saved key opens all {count} encrypted numbers')" "/backups/keys/$name-site_config_backup.json"
  echo "Restore test passed"
}

restore() {
  local name=${1:?Give the name of a backup, such as 20270101_162020-payroll}
  local file=/backups/data/$name-database.sql.gz key
  [[ -f $file ]] || { echo "Not found: $file"; exit 1; }
  key=$(python3 -c "import json, sys; print(json.load(open(sys.argv[1]))['encryption_key'])" \
    "/backups/keys/$name-site_config_backup.json")
  bench --site payroll restore "$file" --force --db-root-username root --db-root-password "$DB_ROOT_PASSWORD"
  bench --site payroll set-config encryption_key "$key"
  bench --site payroll migrate
  bench --site payroll clear-cache
  echo "Restored $name"
}

case ${1:-} in
  loop)
    while true; do
      # Checked often and not at a set hour, because a laptop may be asleep then
      if [[ -z $(find /backups/data -name '*-database.sql.gz' -mmin -1380 2>/dev/null) ]]; then
        back_up || echo "The backup failed. Trying again in 15 minutes." >&2
      fi
      sleep 900 & wait $!
    done ;;
  now) back_up ;;
  test) test_restore ;;
  restore) restore "${2:-}" ;;
  *) echo "Use: loop, now, test or restore NAME"; exit 2 ;;
esac
