"""Extract the numbered drawings printed in KIPRIS specifications."""
import re
from urllib.parse import urlsplit
from urllib.request import urlopen

import pymupdf

from store import database


def figures(document):
    for page in document:
        labels = []
        for block in page.get_text("blocks"):
            if block[6] != 0:
                continue
            # A heading and its first figure label sometimes share a text block.
            caption = re.fullmatch(r"(?:도면)?도면(\d+(?:[-.]\d+|[a-zA-Z가-힣])?)",
                                   re.sub(r"\s+", "", block[4]))
            if caption:
                labels.append((block[1], block[3], caption[1]))
        if not labels:
            continue
        labels.sort()
        images = [pymupdf.Rect(img["bbox"]) for img in page.get_image_info()]
        for index, (_, top, label) in enumerate(labels):
            bottom = labels[index+1][0] if index+1 < len(labels) else page.rect.height-30
            band = pymupdf.Rect(0, top, page.rect.width, bottom)
            if band.is_empty:
                continue
            # Use the union of all image tiles belonging to this figure.
            tiles = [rect for rect in images if rect.get_area()>20 and band.contains(rect)]
            crop = band
            if tiles:
                crop = pymupdf.Rect(tiles[0])
                for tile in tiles[1:]:
                    crop |= tile
                crop = (crop + (-3,-3,3,3)) & band
            scale = min(2.4, 1800/max(crop.width,crop.height))
            image = page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),clip=crop,alpha=False)
            yield "도면 "+label, page.number+1, image.tobytes("png")


def backfill():
    with database() as db:
        rows = db.execute("""SELECT p.patent_id,p.specification_url FROM wiaresearch.patents p
            LEFT JOIN wiaresearch.patent_figure_sets f USING(patent_id)
            WHERE p.authority='KR' AND p.specification_url IS NOT NULL AND f.source_url IS DISTINCT FROM p.specification_url
            ORDER BY p.patent_id""").fetchall()
    for row in rows:
        try:
            url = urlsplit(row["specification_url"])
            if url.scheme != "https" or url.netloc != "plus.kipris.or.kr" or url.path not in (
                "/openapi/fileToss.jsp", "/kiprisplusws/fileToss.jsp"
            ):
                raise ValueError("Unexpected document source")
            with urlopen(url.geturl(),timeout=60) as response:
                pdf = response.read(80*1024*1024+1)
            if len(pdf)>80*1024*1024 or not pdf.startswith(b"%PDF"):
                raise ValueError("Invalid PDF")
            pid = row["patent_id"]
            with pymupdf.open(stream=pdf,filetype="pdf") as document, database() as db:
                db.execute("""INSERT INTO wiaresearch.patent_figure_sets VALUES (%s,%s)
                    ON CONFLICT(patent_id) DO UPDATE SET source_url=excluded.source_url""",(pid,url.geturl()))
                db.execute("DELETE FROM wiaresearch.patent_figures WHERE patent_id=%s",(pid,))
                for ordinal,(label,page,image) in enumerate(figures(document),1):
                    db.execute("""INSERT INTO wiaresearch.patent_figures
                        (patent_id,ordinal,label,page_number,image_data) VALUES (%s,%s,%s,%s,%s)""",
                        (pid,ordinal,label,page,image))
        except Exception as exc:
            print("Patent figure extraction",row["patent_id"],type(exc).__name__,flush=True)


if __name__ == "__main__":
    backfill()
