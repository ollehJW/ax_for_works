import io
import math

import pypdfium2 as pdfium
import torch
from PIL import Image, ImageOps
from transformers import AutoModelForImageTextToText, AutoProcessor

MODEL = "PaddlePaddle/PaddleOCR-VL-1.8"
REVISION = "ca6cbfe01cd8f7a226fdc4d0fcfed35f81695e0f"
MAX_PAGES = 10
MAX_PIXELS = 24_000_000


class InvalidDocument(ValueError):
    pass


def read_pages(data):
    if data.startswith(b"%PDF-"):
        try:
            document = pdfium.PdfDocument(data)
        except pdfium.PdfiumError as exc:
            raise InvalidDocument("PDF를 열 수 없습니다. 암호 설정이나 파일 손상을 확인하세요.") from exc
        with document:
            if not 1 <= len(document) <= MAX_PAGES:
                raise InvalidDocument(f"PDF는 1~{MAX_PAGES}페이지까지 처리합니다.")
            for idx in range(len(document)):
                page = document[idx]
                try:
                    width, height = page.get_size()
                    if min(width, height) <= 0 or not math.isfinite(width + height):
                        raise InvalidDocument("PDF 페이지 크기를 확인하세요.")
                    scale = min(2, 2400 / max(width, height))
                    bitmap = page.render(scale=scale)
                    try:
                        yield bitmap.to_pil().convert("RGB")
                    finally:
                        bitmap.close()
                finally:
                    page.close()
        return
    try:
        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise InvalidDocument("이미지는 2,400만 화소 이하로 첨부하세요.")
            yield ImageOps.exif_transpose(image).convert("RGB")
    except (OSError, Image.DecompressionBombError) as exc:
        raise InvalidDocument("PNG, JPG, WebP 또는 PDF 파일을 첨부하세요.") from exc


class Recognizer:
    def __init__(self):
        self.processor = AutoProcessor.from_pretrained(MODEL, revision=REVISION)
        self.model = AutoModelForImageTextToText.from_pretrained(
            MODEL, revision=REVISION, dtype=torch.bfloat16
        ).to("cuda").eval()

    @torch.inference_mode()
    def recognize(self, data, prompt):
        results = []
        for image in read_pages(data):
            try:
                messages = [{"role": "user", "content": [
                    {"type": "image", "image": image}, {"type": "text", "text": prompt}
                ]}]
                inputs = self.processor.apply_chat_template(
                    messages, tokenize=True, add_generation_prompt=True, return_dict=True,
                    return_tensors="pt",
                    processor_kwargs={"images_kwargs": {"size": {
                        "shortest_edge": self.processor.image_processor.size["shortest_edge"],
                        "longest_edge": 1280 * 28 * 28,
                    }}},
                ).to(self.model.device)
                outputs = self.model.generate(**inputs, max_new_tokens=2048, do_sample=False)
                tokens = outputs[0, inputs["input_ids"].shape[1]:]
                results.append(self.processor.decode(tokens, skip_special_tokens=True))
            finally:
                image.close()
        return results
