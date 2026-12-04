#!/bin/sh
set -e

# compose waits for the db healthcheck, so MySQL is ready here
python manage.py migrate --noinput

exec "$@"
