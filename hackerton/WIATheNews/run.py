"""Run the integrated local application from any working directory."""
from pathlib import Path
import os
from dotenv import load_dotenv
import uvicorn

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    if not (ROOT / "frontend/dist/index.html").is_file():
        raise SystemExit("프론트엔드를 먼저 빌드하세요: npm --prefix frontend ci && npm --prefix frontend run build")
    uvicorn.run("backend.main:app",app_dir=str(ROOT),host="127.0.0.1",port=int(os.getenv("PORT","18280")))
