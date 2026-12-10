# 위아더뉴스

사번으로 로그인해 뉴스레터와 연구 자료를 한 작업 공간에서 다루는 해커톤 제출용 서비스입니다. FastAPI 한 프로세스가 뉴스·연구 API와 프론트엔드 정적 파일을 함께 제공합니다. 작업 데이터는 프로젝트 루트의 SQLite `app.db`에 저장됩니다. 처음 실행하면 스키마와 공개 논문을 소개하는 시연 뉴스레터 한 호가 생성됩니다.

최초 설치, 환경변수별 입력값, 프론트엔드 빌드, 백엔드 실행과 로그인 절차는 [실행 가이드](실행가이드.md)에 정리했습니다.

## 실행

Linux, Python 3.12 또는 3.13, Node.js 22 이상, npm 및 uv를 사용합니다. 압축을 풀고 `WIATheNews` 폴더에서 실행합니다.

```sh
uv venv --python 3.13
uv pip install --python .venv/bin/python -r requirements.txt
cp -n .env.example .env
chmod 600 .env
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python run.py
```

브라우저에서 **http://127.0.0.1:18280** 을 엽니다. 원격 개발 서버에서는 같은 포트를 로컬로 전달합니다. 다른 포트는 `PORT=18281 .venv/bin/python run.py`처럼 지정할 수 있습니다. 소스를 수정한 뒤에는 프론트엔드를 다시 빌드하고 서버를 재시작합니다.

## 심사 시연

로그인 화면에서 **계정 생성**을 눌러 사번, 비밀번호, 이름, 조직·팀·직급, 이메일을 등록합니다. 등록 시 표시되는 복구 코드로 비밀번호를 재설정할 수 있습니다. 기존 시연 뉴스레터와 이전 보관함을 열려면 서버에서 `.venv/bin/python -m backend.accounts`로 시연 계정 `local`의 비밀번호를 설정한 뒤 로그인합니다.

1. **뉴스 구독 → 뉴스레터 보관함**에서 시연 뉴스레터를 열고 HTML을 다운로드합니다. **구독 관리 · 마켓플레이스**에서는 실제 구독 3개의 발행호와 현대위아 업무 주제 목업 8개를 열람하고 구독할 수 있습니다. 운영 발행호 스냅샷은 제출 ZIP의 `backend/editions/published.json.gz`에 포함됩니다.
2. **뉴스레터 만들기**에서는 주제 검토, 출처·검색어 추천, 기사 수집·평가, 기사 선택, 요약 및 뉴스레터 발행을 진행합니다. 자동 수집·발행과 피드백도 같은 DB를 사용합니다.
3. **연구 동향 → 오늘의 화제 논문**에서 논문을 열어 초록, arXiv 원문, PDF를 확인하고 보관합니다. 분야별 연구 동향과 arXiv 조건 검색에서도 같은 상세 화면을 사용합니다.
4. **요약 리포트 생성**은 논문 PDF의 본문과 시각 자료를 모델에 전달해 한국어 HTML을 생성합니다. 생성된 HTML과 토큰량을 DB에 저장하며 같은 논문의 리포트를 재사용합니다.
5. **특허 동향 센싱**은 2개 기술 영역, 대표 특허 10건, 도면 30장을 갖춘 목업입니다. 기술 영역별 출원 통계와 카드에 표시하는 대표 특허 수를 구분합니다.

## 서버 설정

`.env.example`을 복사해 서버의 `.env`에 입력합니다. 키는 브라우저로 전달되지 않습니다.

| 기능 | 설정 |
|---|---|
| 뉴스 추천·분석·요약 | Azure OpenAI 호환 엔드포인트 `OPENAI_BASE_URL`, 키 `OPENAI_API_KEY`, API 버전 `OPENAI_API_VERSION`, 배포 이름 `OPENAI_MODEL` |
| 논문 PDF 리포트 | 같은 엔드포인트와 키 사용. `RESEARCH_MODEL`에 별도 배포 이름을 지정할 수 있으며 비워 두면 뉴스 모델 사용 |
| 뉴스 검색 | `EXA_API_KEY` |
| 이메일 발송 | `GMAIL_USER`, `GMAIL_APP_PASSWORD` |
| 자동 수집·발행 | `WIANEWS_SUBSCRIPTION_COLLECTION_ENABLED`, `WIANEWS_SUBSCRIPTION_PUBLICATION_ENABLED`에 1 또는 0 |

설정 변경 후 서버를 재시작합니다. 보관함의 시연 뉴스레터와 특허 명세서는 외부 키 없이 열립니다. 논문 실시간 검색·수집 및 PDF 다운로드에는 인터넷 연결이 필요합니다. 개인 구독과 논문 보관함은 로그인 계정별로 관리합니다.

## 소스 구성

- `backend/` — 뉴스 수집·구독·발행·메일과 SQLite 초기화
- `backend/integrations/llm_client.py` — 뉴스와 논문이 공유하는 서버 측 모델 클라이언트
- `backend/research/` — 공개 논문 공급자 연동, 자료 캐시, PDF 추출 및 리포트
- `frontend/src/` — 뉴스 작업 화면
- `frontend/public/research/` — 논문·특허 작업 화면과 도면
- `frontend/public/workspace-nav.js` — 두 영역의 공통 메뉴
- `frontend/public/wiathenews.webp` — 투명 배경으로 제작한 서비스 로고
- `run.py` — 통합 실행 진입점

제출 ZIP은 소스, 도면·로고, 의존성 목록과 설정 예시를 포함합니다. 개인 키·실행 DB·가상환경·설치된 패키지는 각 실행 환경에서 관리합니다.
