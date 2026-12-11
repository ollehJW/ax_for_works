"""Render selected sheets from temporary USPTO gazettes."""
from contextlib import contextmanager
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock, BoundedSemaphore
from urllib.request import urlopen

import pymupdf

from google_patent_worker import sheet_marker


downloads = BoundedSemaphore(4)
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


@contextmanager
def temporary_pdf(publication):
    match = re.fullmatch(r"US(\d{11})A\d", publication)
    if not match:
        raise ValueError("Invalid publication number")
    url = "https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/" + match[1]
    with NamedTemporaryFile() as temp:
        with downloads, urlopen(url, timeout=180) as response:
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
        yield Path(temp.name)


def render(page, width):
    scale = min(2.5, width / max(page.rect.width, page.rect.height))
    return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png")


def render_sheet(publication, page, ordinal, sheet_count):
    if not re.fullmatch(r"US\d{11}A\d", publication) or page < 1:
        raise ValueError("Invalid drawing reference")
    try:
        with temporary_pdf(publication) as pdf, pdf_lock, pymupdf.open(pdf) as doc:
            if doc.metadata["title"] != publication[2:-2]:
                raise ValueError("Unexpected publication in USPTO response")
            return render(doc[page-1], 1800)
    except IncompleteGazette as exc:
        with pdf_lock, open_drawing_prefix(publication, exc.prefix) as doc:
            expected = (ordinal, sheet_count)
            if page > len(doc) or sheet_marker(doc[page-1], expected) != expected:
                raise ValueError("Cannot verify the requested USPTO sheet")
            return render(doc[page-1], 1800)
