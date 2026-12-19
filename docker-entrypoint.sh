#!/bin/sh
set -e

python manage.py migrate --noinput

if [ "${SEED_PRODUCTS:-0}" = "1" ]; then
  python manage.py seed_products
fi

exec "$@"
