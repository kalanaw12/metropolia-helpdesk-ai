"""Entry point for serving the app.

    python wsgi.py                       development server on http://127.0.0.1:5000
    gunicorn -w 2 -b 0.0.0.0:8000 wsgi:app   production (Linux / Docker)
"""

import os

from app import create_app, preload_index

app = create_app()
# Load the model and build the search index now, so the first question is fast.
preload_index(app)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")))
