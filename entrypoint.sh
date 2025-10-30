#!/bin/sh
set -e

# Find all HTML templates and add them as reload-extra-file
extra_files=$(find /app/src/antibody_analysis/templates -name "*.html" -printf "--reload-extra-file %p ")

# Start Gunicorn with hot reload for .py and .html
exec gunicorn --reload --reload-engine=poll $extra_files irregulab_django.wsgi:application -b 0.0.0.0:5000
