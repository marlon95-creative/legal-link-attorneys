#!/bin/sh
set -e
python manage.py migrate --noinput
python manage.py createcachetable
python manage.py bootstrap_admin || true
exec gunicorn config.wsgi:application -c gunicorn.conf.py
