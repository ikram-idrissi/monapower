#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
exec gunicorn --bind=0.0.0.0 --timeout 600 --access-logfile - --error-logfile - monapower.wsgi:application
