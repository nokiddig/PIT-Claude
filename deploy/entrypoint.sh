#!/bin/sh
set -e
# Migrations run once per start; with several web replicas run them as a separate release step instead.
if [ "${SKIP_MIGRATE:-0}" != "1" ]; then
  python manage.py migrate --noinput
  python manage.py createcachetable
fi
python manage.py collectstatic --noinput >/dev/null
exec "$@"
