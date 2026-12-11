"""Import saved Google Patents search pages without treating search hits as verified IPC matches."""
import argparse
from datetime import date
import json
from pathlib import Path
import re

from psycopg.types.json import Jsonb
from store import database


def import_pages(paths, month):
    if month.day != 1:
        raise ValueError("Expected first day of a month")
    with database() as db, db.cursor() as cursor:
        for path in paths:
            response = json.loads(path.read_text())
            if response.get("search_metadata", {}).get("status") != "Success":
                raise ValueError(f"Unsuccessful search response in {path.name}")
            records = []
            for row in response.get("organic_results", []):
                publication = re.sub(r"[\s/-]", "", row["publication_number"]).upper()
                published = date.fromisoformat(row["publication_date"])
                if not re.fullmatch(r"US\d{11}A\d", publication) or published.replace(day=1) != month:
                    continue
                records.append((publication, published, row["title"], Jsonb(row)))
            cursor.executemany("""
                INSERT INTO wiaresearch.google_patent_candidates
                    (publication_number, published_on, title, search_result)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (publication_number) DO NOTHING
            """, records)
            db.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--month", required=True, type=date.fromisoformat)
    parser.add_argument("pages", nargs="+", type=Path)
    args = parser.parse_args()
    import_pages(args.pages, args.month)
