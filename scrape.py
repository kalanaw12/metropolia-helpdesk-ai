"""Collect course data into the database.

    python scrape.py                  try the live study guide, fall back to sample data
    python scrape.py --sample         load the labelled sample dataset only
    python scrape.py --import-json F  load courses from a JSON file (e.g. an official export)

The live site currently blocks automated access with a browser check, so in
practice the first command ends up loading the sample data. See README.
"""

import argparse
import json
import sys
from pathlib import Path

from app import create_app
from app.extensions import db
from app.models import Meta
from app.services.data_loader import load_courses, load_sample
from app.services.scraper import MIN_DELAY, scrape


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--sample", action="store_true", help="load the sample dataset only")
    parser.add_argument("--import-json", type=Path, help="load courses from a JSON file")
    parser.add_argument("--max-pages", type=int, default=50, help="max course pages to fetch")
    parser.add_argument("--delay", type=float, default=MIN_DELAY,
                        help="seconds between requests (robots.txt Crawl-delay wins if longer)")
    args = parser.parse_args(argv)

    app = create_app()
    with app.app_context():
        if args.import_json:
            payload = json.loads(args.import_json.read_text(encoding="utf-8"))
            records = payload["courses"] if isinstance(payload, dict) else payload
            # A file that says {"sample": true} holds invented courses and keeps that label.
            is_sample = isinstance(payload, dict) and payload.get("sample") is True
            counts = load_courses(records, source="sample" if is_sample else "scraped")
            print(f"Imported {args.import_json}: {counts}")
            return 0
        if args.sample:
            print(f"Sample data loaded: {load_sample()}")
            return 0

        print("Trying the live study guide (robots.txt, >=10 s between requests)...")
        result = scrape(max_pages=args.max_pages, delay=args.delay)
        Meta.set("last_scrape", result.message)
        db.session.commit()
        print(result.message)
        if result.courses:
            print(f"Loaded: {load_courses(result.courses, source='scraped')}")
        else:
            print("No live data. Loading the clearly labelled SAMPLE dataset instead.")
            print(f"Sample data loaded: {load_sample()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
