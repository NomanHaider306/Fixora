#!/bin/bash
set -e

# Use an isolated virtualenv in /tmp to satisfy PEP 668 (externally-managed-environment)
# without adding venv files to the deployment bundle.
if command -v uv >/dev/null 2>&1; then
  uv venv /tmp/venv
  source /tmp/venv/bin/activate
  uv pip install -r requirements.txt
else
  python3 -m venv /tmp/venv
  source /tmp/venv/bin/activate
  pip install -r requirements.txt
fi

python manage.py collectstatic --noinput --clear
python manage.py migrate --noinput
