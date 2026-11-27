#!/bin/sh
# Nightly database backup, keeps 14 days. Add to cron:  0 2 * * * /opt/zynet/deploy/backup.sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p backups
docker compose exec -T db pg_dump -U zynet -Fc zynet > "backups/zynet-$(date +%F).dump"
find backups -name 'zynet-*.dump' -mtime +14 -delete
