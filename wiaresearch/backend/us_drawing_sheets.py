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


class IncompleteGazette(ValueError):
    def __init__(self, message, temp):
        super().__init__(message)
        temp.seek(0)
        self.prefix = temp.read()


def open_drawing_prefix(publication, raw):
    """Read complete page objects from USPTO's image-only PDF layout after loss of its trailer.

    Never cache this as a gazette. The caller must validate every printed drawing sheet
    number and the total before accepting images from this temporary document.
    """
    with pymupdf.open(stream=raw, filetype="pdf") as damaged:
        if (damaged.metadata["title"] != publication[2:-2] or damaged.metadata["creator"] != "USPTO PDF Builder"
                or damaged.pdf_catalog() != 3 or damaged.xref_get_key(3, "Pages") != ("xref", "4 0 R")):
            raise ValueError("Unrecognized USPTO drawing prefix")
        ids = [i for i in range(1, damaged.xref_length())
               if damaged.xref_get_key(i, "Type") == ("name", "/Page")]
        # This builder emits one page, its contents, and its scan in adjacent objects.
        # Discard the last page: its image stream may have been interrupted.
        if len(ids) < 3 or ids != list(range(10, 10 + 3*len(ids), 3)):
            raise ValueError("Cannot establish original page order")
        final_page = str(ids.pop()).encode() + b" 0 obj"
        end = max(raw.rfind(sep + final_page) for sep in (b"\r", b"\n"))
        if end < 0:
            raise ValueError("No complete page boundary")
    kids = b" ".join(f"{i} 0 R".encode() for i in ids)
    tree = b"4 0 obj\n<< /Type /Pages /Count %d /Kids [%s] >>\nendobj\n" % (len(ids), kids)
    doc = pymupdf.open(stream=raw[:end] + b"\n" + tree + b"trailer\n<< /Root 3 0 R /Info 1 0 R >>\n%%EOF\n",
                       filetype="pdf")
    if len(doc) != len(ids) or doc.get_toc():
        doc.close()
        raise ValueError("Cannot independently verify drawing range")
    return doc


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
                    expected = response.headers.get("Content-Length")
                    if expected is not None and size != int(expected):
                        raise IncompleteGazette(f"Incomplete USPTO PDF ({size} of {expected} bytes)", temp)
                    temp.flush()
                    temp.seek(max(0, size-4096))
                    if b"%%EOF" not in temp.read():
                        raise IncompleteGazette("Missing USPTO PDF trailer", temp)
                    with pdf_lock, pymupdf.open(temp.name) as doc:
                        if not doc.is_pdf or not len(doc):
                            raise ValueError("Empty USPTO PDF")
                    os.replace(temp.name, path)
                finally:
                    Path(temp.name).unlink(missing_ok=True)
    return path
