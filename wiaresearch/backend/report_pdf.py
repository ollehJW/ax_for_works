"""Extract page-numbered evidence and render original PDF visuals in a bounded subprocess."""
import base64
import json
import re
import resource
import sys

import pymupdf

CAPTION = re.compile(r"(?im)^\s*(?:fig(?:ure)?\.?|table)\s*[0-9IVX]+\s*[:.\-–]", re.I)


def extract(path):
    with pymupdf.open(path) as doc:
        if not 0 < len(doc) <= 400:
            raise ValueError("Unsupported page count")
        pages, candidates = [], []
        for idx, page in enumerate(doc):
            text = page.get_text(sort=True).strip()
            pages.append(text)
            captions = CAPTION.findall(text)
            images = [pymupdf.Rect(item["bbox"]) & page.rect for item in page.get_image_info()]
            images = [r for r in images if r.width > 70 and r.height > 50]
            if captions or images or not text:
                candidates.append((bool(captions), len(images), idx, images))
        if not candidates:
            candidates.append((False, 0, 0, []))
        # Favor captioned pages. For a lone large raster figure, render it directly;
        # render the page for multi-panel figures, vector plots and tables.
        visuals = {}
        for _, _, idx, images in sorted(candidates, key=lambda c:(not c[0], c[2]))[:8]:
            page = doc[idx]
            clip = images[0] if len(images)==1 and not page.rotation else page.rect
            zoom = min(3, 1150/max(clip.width, clip.height))
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom,zoom),clip=clip,colorspace=pymupdf.csRGB,alpha=False)
            visuals[str(idx+1)] = base64.b64encode(pix.tobytes("jpeg",jpg_quality=82)).decode()
        # Keep all pages represented when a long paper exceeds the text budget.
        per_page = max(200, 115000//len(pages))
        text = "\n".join(f"[p.{i}] {t}" if len(t)<=per_page else
                         f"[p.{i}] {t[:per_page*2//3]} … {t[-per_page//3:]}"
                         for i,t in enumerate(pages,1))
        return {"text":text,"visuals":visuals,"pages":len(doc)}


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_AS,(1500*1024**2,1500*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(55,60))
    print(json.dumps(extract(sys.argv[1]),ensure_ascii=False))
