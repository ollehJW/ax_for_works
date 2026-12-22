# Confluence Studio

소개 페이지는 https://axforwork.wia.co.kr/confluencestudio/ 이며 서비스 작업 화면은 https://axforwork.wia.co.kr/confluencestudio/agent 이다. 플랫폼 게이트웨이가 로그인 세션을 확인하고, 로그인이 필요하면 플랫폼 로그인 화면으로 이동한 뒤 Studio로 복귀한다. 프런트엔드는 기본 포트 1008에서 서비스 경로 아래의 API 요청을 루프백 백엔드(1018)로 전달한다.

## 실행

1. `pip install -r requirements.txt`로 서비스 전용 환경을 준비한다.
2. 운영 데이터베이스에 `backend/schema.sql`을 적용한다. 서비스는 `platform.sessions`와 `platform.accounts`를 조회하고 `confluence_studio.connections`에 연결 정보를 저장한다.
3. 서비스 전용 Fernet 키를 한 번 생성해 저장소 밖에 권한 0600으로 보관한다. 기존 토큰을 복호화할 때 같은 키가 필요하다. 예: `(umask 077; set -C; python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())' > /private/service/token.key)`.
4. 비공개 환경 파일에 `AX_DB_HOST`, `AX_DB_PORT`, `AX_DB_NAME`, `AX_DB_USER`, `AX_DB_PASSWORD`, `STUDIO_KEY_FILE`(키 파일 경로), `CONFLUENCE_BASE_URL`(https://hmgwia.atlassian.net/wiki), `CONFLUENCE_CLOUD_ID`(해당 사이트의 /_edge/tenant_info에서 확인한 cloudId)을 지정한다.
5. 서비스 디렉터리에서 서비스 가상환경을 활성화한 뒤 `python ../ops/shared-llm.py confluencestudio -- python -m uvicorn backend.main:app --host 127.0.0.1 --port 1018 --env-file /private/service/backend.env --no-access-log`와 `npm start`를 실행한다. 로그인 페이지 주소는 `PLATFORM_LOGIN_URL`로 설정할 수 있다.

## 연결 확인

`GET /api/health`는 DB 테이블과 암호화 키 준비 상태를 확인한다. 화면을 열면 암호화해 저장한 Atlassian 이메일과 API 토큰으로 Confluence Cloud의 현재 사용자 프로필을 조회한다. 최초 연결과 만료 시에는 입력 폼을, 일시적인 통신 장애 시에는 재시도 버튼을 표시한다. 토큰 교체는 새 토큰으로 프로필 확인에 성공한 후 반영된다.

## 초안 작성과 미리보기

운영 백엔드는 플랫폼의 `ops/shared-llm.py confluencestudio -- <기존 실행 명령>`으로 실행한다. 공통 Azure 연결 설정은 기존 비공개 LLM 환경 파일에서 상속한다. Studio의 배포 모델은 그 파일의 `CONFLUENCESTUDIO_OPENAI_MODEL=gpt-6.1-sol`로 지정하며, 변경 후 Studio 백엔드를 재시작한다. 로컬에서도 같은 런처와 `--config` 옵션으로 개발용 설정 파일을 지정할 수 있다.

초안 생성에는 작성 요청과 첨부 자료의 텍스트를 사용한다. PDF와 Office에 포함된 지원 이미지(PNG/JPEG 등)는 시각 입력으로 전달하고 미리보기의 관련 문단에 표시한다. Markdown과 HTML의 외부 이미지는 설명과 URL을 자료로 사용한다. 형식별 지침은 backend/authoring/prompts에 있으며, 파일을 첨부하지 않으면 공통 지침만 적용한다. 서로 다른 이미지 48개, 추출 이미지 합계 20 MiB까지 지원한다. 첨부는 8 MiB, 추출 본문은 60,000자까지 지원한다. 1단계에서 자료 또는 작성 방식 프롬프트를 입력하고 스페이스와 상위 페이지를 선택한다. 초안을 생성하면 2단계로 이동한다. 왼쪽 채팅에서 수정 사항을 요청하면 오른쪽 문서에 반영되며 페이지 제목을 직접 입력할 수도 있다. 3단계에서 제목과 발행 위치를 확인한 뒤 페이지 발행을 누르면 선택한 상위 페이지 아래에 본문을 게시하고 이미지와 수식을 첨부한다. 미리보기는 개인 토큰으로 Confluence의 `contentbody/convert/view`를 호출하며 선택한 상위 페이지가 있으면 렌더링 문맥으로 전달한다. 렌더링한 본문의 표와 텍스트를 표시하고, 외부 리소스와 동적 매크로 실행은 제외한다.

복잡한 수식은 공통 프롬프트에서 `<p><code>latex: …</code></p>`로 요청한다. Studio는 로컬에서 수식을 PNG 첨부 참조로 변환하며, Storage Format의 `ac:alt`에 LaTeX 원식을 보존한다. 렌더링할 수 없는 표현은 원식으로 표시한다. 챕터 제목에는 일관된 번호 또는 글머리표를 사용하고, 본문의 독립된 문단·표·그림·목록·박스 사이에는 빈 문단 한 줄을 두며, 가이드에는 제목이 ‘가이드’인 기본 Tip 매크로를 사용한다.

## 템플릿 관리

연결된 Confluence 페이지의 URL을 입력하면 개인 토큰으로 원본의 정적 본문을 미리 본다. 추출할 때 같은 버전인지 확인하고, 본문 값과 첨부 이름을 제거한 구조를 모델에 전달한다. 템플릿 관리에는 용도, 순서별 섹션과 입력 지침, 서식 규칙이 표시된다. 템플릿은 플랫폼 사용자 및 연결된 Confluence 계정별로 저장하며 추출 결과를 확인한 뒤 템플릿 저장에서 이름을 입력해 저장한다. 같은 원본을 다시 저장하면 해당 양식을 갱신한다. 페이지 작성에서 템플릿을 고르면 새로운 자료를 이 구조에 맞춰 작성하며 자료가 없으면 채울 자리만 포함한 초안을 만든다.

## 운영 집계와 페이지 기록

Studio의 DB 세션과 API는 한국 시간대(`Asia/Seoul`)를 사용한다. 시간 컬럼은 PostgreSQL의 `timestamptz`로 관리한다. 외부 집계 도구에서도 일자별 집계 시 `Asia/Seoul`을 지정한다.

`user_activity.action`은 기능 영역이고, `event_kind`는 메뉴 방문 또는 사용자 작업이다. 방문 수는 `event_kind='방문'`, 작업 요청 수는 `event_kind='작업'`으로 집계하고 성공 건수에는 `outcome='success'`를 적용한다. 자동 저장과 미리보기 렌더링은 집계에서 제외한다.

`write_pages.page_id`는 초안부터 발행까지 유지되는 UUID다. 발행된 Confluence 페이지 번호는 `confluence_page_id`에서 확인한다. 수정 대화는 `modification_chats`에서 같은 `page_id`로 조회하고 `turn_no`로 정렬한다. 기존 작업 기록을 사용하던 설치는 백엔드 중지 후 서비스 환경에서 `python -m backend.migrations.page_activity`를 실행하고 재시작한다.

페이지 편집 작업은 `edit_pages`에 저장한다. `modification_chats.page_id`는 작성 작업, `edit_page_id`는 편집 작업을 참조하며 한 대화에는 둘 중 하나만 설정된다. 기존 설치에 `backend/schema.sql`을 적용하면 작성 기록과 대화를 유지하면서 편집 기록 스키마가 추가된다.
