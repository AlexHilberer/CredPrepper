#!/bin/sh
set -e
python manage.py migrate --noinput
python manage.py import_exams /data --if-empty
exec gunicorn config.wsgi --bind 0.0.0.0:8000 --workers 2 --threads 4 --timeout 600
