"""Restore US application layout from the published text and gazette drawing bookmarks."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import re
from urllib.error import URLError
from urllib.request import urlopen

from lxml import html
import pymupdf
from psycopg.types.json import Jsonb

from store import database
from us_pdf_text import extract as extract_pdf_text


def lines(node):
    # Block elements delimit claim limitations. Inline elements also occur inside words.
    parts = []
    def visit(element):
        if element.tag in ("div", "p", "li", "br", "tr", "heading"):
            parts.append("\n")
        if element.text:
            parts.append(" ".join(element.text.splitlines()))
        for child in element:
            visit(child)
            if child.tail:
                parts.append(" ".join(child.tail.splitlines()))
        if element.tag in ("div", "p", "li", "tr"):
            parts.append("\n")
    visit(node)
    return [" ".join(line.split()) for line in "".join(parts).splitlines() if line.strip()]


def document_layout(page, publication):
    root = html.parse(BytesIO(page), parser=html.HTMLParser(encoding="utf-8"))
    return structured_document(root, publication)


def normalize_canceled_range(claim):
    """Google sometimes prints the first number separately, e.g. '1. -14. (canceled)'."""
    start = str(claim["number"])
    if not start.isdecimal():
        return claim
    body = " ".join(claim["lines"]).strip()
    match = re.fullmatch(
        rf"(?:{re.escape(start)}[.)]?\s*)?[-–—−]\s*(\d+)[.)]?\s*(\(?cancel(?:led|ed)?\)?[.]?)",
        body, re.IGNORECASE,
    )
    if not match or int(match[1]) <= int(start):
        return claim
    return {**claim, "number": f"{start}-{match[1]}", "lines": [match[2]]}


def structured_document(root, publication):
    if root.xpath('string(//dd[@itemprop="publicationNumber"])').strip() != publication:
        raise ValueError("Publication number mismatch")
    claims = []
    for node in root.xpath('//section[@itemprop="claims"]//div[@num and contains(@class,"claim")]'):
        body = lines(node)
        if body:
            marker = re.match(r"^(\d+(?:\s*[-–]\s*\d+)?)\s*[.)]\s*", body[0])
            number = marker[1] if marker else node.get("num").lstrip("0")
            if marker:
                body[0] = body[0][marker.end():]
            claims.append(normalize_canceled_range(dict(number=number, lines=body)))
    sections = []
    selector = '//section[@itemprop="description"]//*[self::heading or contains(concat(" ",@class," "), " description-line ")]'
    for node in root.xpath(selector):
        body = " ".join(lines(node))
        if node.tag == "heading":
            sections.append(dict(title=body, paragraphs=[]))
        elif body:
            if not sections:
                sections.append(dict(title="", paragraphs=[]))
            sections[-1]["paragraphs"].append(dict(number=node.get("num") or "", text=body))
    if not claims or not any(s["paragraphs"] for s in sections):
        raise ValueError("Incomplete structured text")
    return dict(claims=claims, sections=sections)


def read_url(url, limit):
    with urlopen(url, timeout=100) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Document exceeds size limit")
    return data


def drawing_pages(document):
    toc = [(title.strip().lower(), page) for level,title,page in document.get_toc() if level == 1]
    for index,(title,start) in enumerate(toc):
        if title in ("drawings", "drawing"):
            if index + 1 >= len(toc):
                raise ValueError("Missing end of drawings")
            end = toc[index+1][1]
            if not 1 <= start < end <= len(document):
                raise ValueError("Invalid drawing range")
            return range(start,end)
    if any(title in ("specification","claims") for title,_ in toc):
        return range(0)
    raise ValueError("No recognizable PDF bookmarks")


def attach_pdf_text(layout, pdf):
    extracted = extract_pdf_text(pdf, [c["number"] for c in layout["claims"]])
    # Keep the PDF transcription separate: OCR can change symbols or drop a
    # final claim even when the recognized claim numbers are consecutive.
    layout["pdf_title"] = extracted["title"]
    layout["pdf_claims"] = extracted["claims"]
    return layout


def restore(row):
    pid = row["patent_id"]
    try:
        url = row["specification_url"]
        if not url:
            numbers = [key for key in row["source_records"] if re.fullmatch(r"\d{11}", key)]
            if len(numbers) != 1:
                raise ValueError("Ambiguous publication number")
            url = "https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/" + numbers[0]
        match = re.fullmatch(r"https://image-ppubs\.uspto\.gov/dirsearch-public/print/downloadPdf/(\d{11})",url)
        if not match:
            raise ValueError("Unknown gazette URL")
        publication = next((key for key in row["source_records"]
                            if re.fullmatch("US"+match[1]+r"A[1-9]",key)), "US"+match[1]+"A1")
        try:
            page = read_url(f"https://patents.google.com/patent/{publication}/en", 30_000_000)
        except (URLError, TimeoutError):
            layout = {"claims": [], "sections": []}
        else:
            layout = document_layout(page,publication)
        raw = read_url(url,150_000_000)
        with pymupdf.open(stream=raw,filetype="pdf") as pdf, database() as db:
            attach_pdf_text(layout, pdf)
            if not layout["claims"]:
                if not layout["pdf_claims"]:
                    raise ValueError("No readable claims in either source")
                layout["claims"] = layout["pdf_claims"]
                layout["claims_source"] = "PDF"
            pages = drawing_pages(pdf)
            db.execute("SELECT patent_id FROM wiaresearch.patents WHERE patent_id=%s FOR UPDATE",(pid,))
            if not pages and db.execute("SELECT 1 FROM wiaresearch.patent_figures WHERE patent_id=%s LIMIT 1",(pid,)).fetchone():
                raise ValueError("Drawing bookmarks conflict with stored sheet")
            db.execute("""UPDATE wiaresearch.patents SET us_document=%s,specification_url=%s,
                        title=coalesce(nullif(trim(title),''),%s) WHERE patent_id=%s""",
                       (Jsonb(layout),url,layout["pdf_title"],pid))
            db.execute("""INSERT INTO wiaresearch.patent_figure_sets VALUES (%s,%s)
                ON CONFLICT(patent_id) DO UPDATE SET source_url=excluded.source_url""",(pid,url))
            db.execute("DELETE FROM wiaresearch.patent_figures WHERE patent_id=%s",(pid,))
            for ordinal,number in enumerate(pages,1):
                pix = pdf[number-1].get_pixmap(dpi=150,alpha=False)
                db.execute("INSERT INTO wiaresearch.patent_figures VALUES (%s,%s,%s,%s,%s)",
                           (pid,ordinal,f"시트 {ordinal}",number,pix.tobytes("png")))
        print(pid,len(layout["claims"]),len(pages),flush=True)
        return True
    except Exception as exc:
        print(pid,type(exc).__name__,str(exc)[:120],flush=True)
        return False


if __name__ == "__main__":
    with database() as db:
        rows = db.execute("""SELECT patent_id,specification_url,source_records FROM wiaresearch.patents
            WHERE authority='US' AND us_document IS NULL ORDER BY patent_id""").fetchall()
    with ThreadPoolExecutor(max_workers=3) as pool:
        if not all(list(pool.map(restore,rows))):
            raise SystemExit(1)
