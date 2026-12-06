release: python -m flask --app app db upgrade && python -m flask --app app init-data && python -m flask --app app seed-demo
web: gunicorn --workers 1 --threads 8 --timeout 120 --bind 0.0.0.0:$PORT wsgi:app
