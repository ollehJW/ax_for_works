"""Fetch and atomically cache public USPTO gazettes for background drawing extraction."""
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock, BoundedSemaphore
from urllib.request import urlopen

import pymupdf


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
            with downloads, urlopen(url, timeout=180) as response, NamedTemporaryFile(dir=CACHE, delete=False) as temp:
                try:
                    size = 0
                    while chunk := response.read(256 * 1024):
                        if size == 0 and not chunk.startswith(b"%PDF"):
                            raise ValueError("Invalid USPTO PDF")
                        size += len(chunk)
                        if size > 512_000_000:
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
