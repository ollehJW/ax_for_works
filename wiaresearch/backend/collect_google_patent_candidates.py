"""Collect a month's US Google Patents search candidates with a bounded SerpApi budget."""
import argparse
from calendar import monthrange
from datetime import date
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from collect_patents import interest_ipc
from store import database
from import_google_patent_candidates import import_pages


class Search:
    def __init__(self, month, directory, budget):
        with database() as db:
            self.codes = interest_ipc(db)
        self.month = month
        self.directory = directory
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.budget = budget
        self.refresh_before = 0
        self.force_root = False

    def page(self, query, start, end, page):
        params = dict(engine="google_patents", q=query, country="US", status="APPLICATION",
                      after=f"publication:{self.month:%Y%m}{start:02d}",
                      before=f"publication:{self.month:%Y%m}{end:02d}",
                      num=100, dups="language", page=page)
        digest = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
        path = self.directory / (digest + ".json")
        root = page == 1 and query == " OR ".join(self.codes)
        if path.exists() and (not root or not self.force_root) and (root or path.stat().st_mtime >= self.refresh_before):
            result = json.loads(path.read_text())
        else:
            if self.budget <= 0:
                raise RuntimeError("Query budget exhausted; cached pages are available for resumption")
            self.budget -= 1
            url = "https://serpapi.com/search.json?" + urlencode(dict(params, api_key=os.environ["SERPAPI_KEY"]))
            with urlopen(url, timeout=90) as response:
                result = json.load(response)
            if result.get("search_metadata", {}).get("status") != "Success":
                raise RuntimeError("Search did not return a successful result")
            for row in result.get("organic_results", []):
                published = date.fromisoformat(row["publication_date"])
                if published.replace(day=1) != self.month or not start <= published.day <= end:
                    raise ValueError("Search returned an out-of-range publication")
            temp = path.with_suffix(f".{os.getpid()}.tmp")
            temp.write_text(json.dumps(result))
            temp.replace(path)
        import_pages([path], self.month)
        return result["search_information"]

    def collect(self, codes, start, end, condition="", depth=0):
        query = " OR ".join(codes)
        if condition:
            query = "(" + query + ") " + condition
        info = self.page(query, start, end, 1)
        pages = info["total_pages"]
        if info["total_results"] <= 100 * pages:
            for page in range(2, pages + 1):
                self.page(query, start, end, page)
            return info["total_results"]
        if len(codes) > 1:
            mid = len(codes) // 2
            for group in (codes[:mid], codes[mid:]):
                self.collect(group, start, end)
            return info["total_results"]
        terms = ("sensor", "network", "data", "vehicle", "signal", "device", "surface", "control", "system")
        if depth >= len(terms):
            raise RuntimeError("Search still exceeds the available page limit")
        for op in ("AND", "NOT"):
            self.collect(codes, start, end, condition + " " + op + " " + terms[depth], depth + 1)
        return info["total_results"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--month", required=True, type=date.fromisoformat)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--query-budget", required=True, type=int)
    args = parser.parse_args()
    if args.month.day != 1 or args.query_budget < 0:
        parser.error("Use the first day of the month and a nonnegative query budget")
    search = Search(args.month, args.cache, args.query_budget)
    last = monthrange(args.month.year, args.month.month)[1]
    for start, end in ((1, 7), (8, 14), (15, 21), (22, last)):
        search.collect(search.codes, start, end)
