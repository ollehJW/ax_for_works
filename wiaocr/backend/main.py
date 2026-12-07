import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import unquote

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .recognition import InvalidDocument, Recognizer

MAX_BYTES = 20 * 1024 * 1024
logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app):
    app.state.engine = await run_in_threadpool(Recognizer)
    app.state.busy = asyncio.Lock()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/api/health")
def health():
    return {"ready": True, "model": "PaddleOCR-VL-1.8"}


@app.post("/api/recognize")
async def recognize(request: Request):
    prompt = unquote(request.headers.get("x-ocr-prompt", "")).strip()
    if not 1 <= len(prompt) <= 500:
        raise HTTPException(400, "인식 프롬프트를 1~500자로 입력하세요.")
    if app.state.busy.locked():
        raise HTTPException(429, "다른 문서를 인식하고 있습니다. 잠시 후 다시 시도하세요.")
    async with app.state.busy:
        buffer = bytearray()
        async for chunk in request.stream():
            if len(buffer) + len(chunk) > MAX_BYTES:
                raise HTTPException(413, "20 MB 이하의 파일을 첨부하세요.")
            buffer.extend(chunk)
        if not buffer:
            raise HTTPException(400, "파일을 첨부하세요.")
        try:
            pages = await run_in_threadpool(app.state.engine.recognize, bytes(buffer), prompt)
        except InvalidDocument as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception:
            logger.exception("OCR inference failed")
            raise HTTPException(500, "인식에 실패했습니다. 파일과 프롬프트를 확인하세요.") from None
        return {"pages": pages}


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "frontend", html=True))
