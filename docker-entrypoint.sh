#!/bin/sh
set -e

# Create or update the database schema.
python -m flask --app app db upgrade

# First start: load the labelled sample data (the live site blocks scrapers, see README).
# Set SCRAPE_ON_START=1 to try the live study guide first; it obeys robots.txt and its 10 s delay.
if [ "${SCRAPE_ON_START:-0}" = "1" ]; then
  python scrape.py --max-pages "${SCRAPE_MAX_PAGES:-50}"
else
  python -m flask --app app init-data
fi

# Compute and cache the embeddings before taking traffic.
python -m flask --app app build-index

# One worker process keeps a single copy of the model in memory; threads handle concurrency.
exec gunicorn --workers 1 --threads "${GUNICORN_THREADS:-4}" --bind 0.0.0.0:8000 \
  --access-logfile - --timeout 60 wsgi:app
