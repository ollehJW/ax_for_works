"""Read the US publication cover and the two-column claims section in reading order."""
import os
import re

import pymupdf


def column(page, side, *, cover=False):
    rect = page.rect
    box = pymupdf.Rect(rect.x0 + side * rect.width / 2, rect.y0,
                       rect.x0 + (side + 1) * rect.width / 2,
                       rect.y0 + rect.height * (0.8 if cover else 1))
    text = page.get_text("text", clip=box, sort=True)
    if len(text.strip()) > 60:
        return text
    # US scans can have page dimensions equal to the raster dimensions.
    # Scale to a fixed printed-page width rather than magnifying a 3300px scan.
    scale = 2600 / rect.width
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=box,
                          colorspace=pymupdf.csRGB, alpha=False)
    data = pix.pdfocr_tobytes(tessdata=os.getenv("TESSDATA_PREFIX", "/data/wiaresearch/tessdata"))
    with pymupdf.open(stream=data, filetype="pdf") as ocr:
        return ocr[0].get_text()


def extract(pdf):
    cover = column(pdf[0], 0, cover=True)
    title = re.search(r"(?ms)^\s*\(54\)\s*(.+?)(?=^\s*\((?:7[123]|2[12]|30)\))", cover)
    result = {"title": " ".join(title[1].split()) if title else None, "claims": []}
    toc = pdf.get_toc()
    for index, (level, name, start) in enumerate(toc):
        if level != 1 or name.strip().lower() != "claims":
            continue
        end = next((p for depth, _, p in toc[index+1:] if depth == 1), len(pdf)+1)
        if not 1 <= start < end <= len(pdf)+1:
            break
        chunks = []
        for page in range(start-1,end-1):
            for side in (0,1):
                text = column(pdf[page],side)
                # Repeated publication/date header and page folio.
                text = re.sub(r"(?im)^\s*(?:US\s+\d{4}/\d+\s*A[1Il9]|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\.?\s+\d+,\s*\d{4})\s*\n(?:\s*\d{1,3}\s*\n)?","",text)
                chunks.append(text)
        text = "\n".join(chunks)
        intro = re.search(r"(?i)(?:what is claimed is|we claim|I claim|the invention claimed is)\s*:", text)
        if intro:
            text = text[intro.end():]
        markers = list(re.finditer(r"(?m)^\s*(\d+(?:\s*[-–]\s*\d+)?)\s*[.)]\s+(?=\S)",text))
        expected = 1
        for idx, marker in enumerate(markers):
            numbers = [int(n) for n in re.findall(r"\d+",marker[1])]
            if numbers[0] != expected or numbers[-1] < expected:
                result["claims"] = []
                break
            stop = markers[idx+1].start() if idx+1<len(markers) else len(text)
            body = " ".join(text[marker.end():stop].split())
            if not body:
                result["claims"] = []
                break
            result["claims"].append({"number":marker[1],"lines":[body]})
            expected = numbers[-1]+1
        break
    return result
