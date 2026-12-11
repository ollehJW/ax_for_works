"""Serve drawing sheets from the corresponding USPTO publication when its Google images are unavailable."""
from functools import lru_cache
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock, BoundedSemaphore
from urllib.request import urlopen

import pymupdf

from google_patent_worker import sheets
from store import database

CACHE = Path(os.getenv("WIARESEARCH_DRAWING_CACHE", "/data/wiaresearch/us-drawing-pdfs"))
downloads = BoundedSemaphore(4)
locks = [Lock() for _ in range(64)]
pdf_lock = Lock()


def cached_pdf(publication):
    match = re.fullmatch(r"US(\d{11})A\d", publication)
    if not match:
        raise ValueError("Invalid publication number")
    path = CACHE / (publication + ".pdf")
    with locks[hash(publication) % len(locks)]:
        if not path.exists():
            CACHE.mkdir(parents=True, exist_ok=True)
            url = "https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/" + match[1]
            with downloads, urlopen(url, timeout=60) as response, NamedTemporaryFile(dir=CACHE, delete=False) as temp:
                try:
                    size = 0
                    while chunk := response.read(256 * 1024):
                        if size == 0 and not chunk.startswith(b"%PDF"):
                            raise ValueError("Invalid USPTO PDF")
                        size += len(chunk)
                        if size > 150_000_000:
                            raise ValueError("USPTO PDF exceeds size limit")
                        temp.write(chunk)
                    temp.flush()
                    with pdf_lock, pymupdf.open(temp.name) as doc:
                        if not doc.is_pdf or not len(doc):
                            raise ValueError("Empty USPTO PDF")
                    os.replace(temp.name, path)
                finally:
                    Path(temp.name).unlink(missing_ok=True)
    return path


@lru_cache(maxsize=1024)
def page_numbers(path):
    with pymupdf.open(path) as pdf:
        return tuple(sheets(pdf, True))


def read(patent_id, ordinal=None):
    with database() as db:
        row = db.execute("""SELECT html_publication FROM wiaresearch.patent_trend_entries
            WHERE patent_id=%s AND authority='US' AND html_publication IS NOT NULL""", (patent_id,)).fetchone()
    if not row:
        raise KeyError(patent_id)
    path = cached_pdf(row["html_publication"])
    with pdf_lock:
        pages = page_numbers(path)
        if ordinal is None:
            return [{"ordinal": i, "label": f"도면 {i}", "page_number": n} for i,n in enumerate(pages,1)]
        if not 1 <= ordinal <= len(pages):
            raise KeyError(ordinal)
        with pymupdf.open(path) as doc:
            page = doc[pages[ordinal-1]-1]
            scale = min(2.5, 1800 / max(page.rect.width, page.rect.height))
            return page.get_pixmap(matrix=pymupdf.Matrix(scale,scale), alpha=False).tobytes("png")
