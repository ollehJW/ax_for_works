# GSSO 연동 준비 (2026-12-17)

현재 범위는 React Agent 연결 테스트다. 플랫폼 로그인 및 FastAPI 세션 발급으로 연결되지 않으며, MFA 적용 완료를 의미하지 않는다.

## 브라우저 Agent

- 공급사 React SDK 10.0.261216 / core-js 10.0.260827 사용.
- React / React DOM 19.3.0, Vite 7.3.6, React Router 미사용 구성.
- 등록된 로그인 URL: `https://axforwork.wia.co.kr/nssoagent/login`.
- 테스트 시작: `https://axforwork.wia.co.kr/sso-check`.
- `/nssoagent/*` 직접 접근 시 SPA 문서를 반환한다. API 및 다른 파일 경로에는 SPA fallback을 적용하지 않는다.
- SSO 테스트 문서에만 GSSO origin으로의 연결/폼 전송을 허용한다.
- SDK 서명 검증은 켠 상태를 유지한다.

별도 전달받은 아래 파일을 `gsso/`에 배치해야 `npm ci`가 가능하다. XML과 SDK 압축파일은 Git에 보관하지 않는다.

```
nets-nsso-agent-core-js-10.0.260827.tgz
nets-nsso-agent-react-10.0.261216.tgz
agentconfig.xml
```

일반 빌드에서는 SSO 테스트 설정이 비활성화된다. 운영 도메인에서 테스트할 빌드:

```sh
cd frontend
npm ci --ignore-scripts
AX_GSSO_CONFIG=../gsso/agentconfig.xml npm run build
```

운영에서는 `frontend/.env.production.local`에 `AX_GSSO_CONFIG=../gsso/agentconfig.xml`을 지정하여 일반 `npm run build`에서도 설정을 유지한다. 이 로컬 환경 파일은 Git에 넣지 않는다. 명령행 환경변수가 우선하며, 지정한 XML 파일이 없으면 빌드가 실패한다. 개발 환경에는 이 설정을 복사하지 않는다.

2026-12-18 재빌드에서 일회성 환경변수가 누락되어 SSO 테스트 설정이 사라진 것을 확인하여, 위 운영 전용 환경 파일을 읽도록 보완했다.

공급사 가이드대로 브라우저용 XML을 JS 번들에 포함하므로 브라우저에서 읽을 수 있다. 반드시 React용 XML만 사용하며, 백엔드 `token.api.key` 또는 개인키를 넣어서는 안 된다. 원본 XML은 수정하지 않는다. 빌드 결과를 Git에 넣지 않는다.

브라우저에서 인증 완료 후 사용자 ID 표시, 로그아웃, 콜백 새로고침을 확인해야 한다. HTTP 200이나 빌드 성공만으로 인증 성공을 판단하지 않는다. 테스트는 기존 AX 세션을 발급하거나 회수하지 않는다.

## NETS에 추가 요청할 내용

백엔드는 Python/FastAPI이다. React Agent의 `useAuthnToken()`으로 얻는 `NSSO-CODE`, `NSSO-TOKEN`을 서버에서 검증하고 인증된 사용자 ID를 받는 지원 방식을 요청한다.

1. Python 지원 SDK 또는 공식 서버 간 검증 API 명세 및 예제.
2. Python 직접 연동이 없으면 Java/.NET API Agent를 내부 검증 서비스로 사용하는 지원 여부와 해당 라이브러리.
3. API Agent용 `agentconfig.xml`, 등록된 `token.api.key`, 실제 Token API URL 및 백엔드 식별 IP. 비밀 키는 별도 보안 경로로 전달 요청.
4. 인증 사용자 ID가 사번인지 loginid인지, 토큰 만료/로그아웃/중복 로그인/MFA 정책 검증 방식.

근거: 상세 In-house 연동 가이드 19장(API 보호를 위한 Agent 적용), 인쇄 페이지 454–457. React용 XML과 API Agent용 XML은 다르다. 현재 받은 파일은 React용이며, 문서의 서버 검증 구현 예제는 Java/.NET이다.

서버 검증 확보 후 검증된 ID를 기존 활성 계정에 매핑하고, 기존 세션 발급 및 만료/로그아웃 정책을 연결한다. 브라우저가 보내는 사용자 ID만으로 로그인시키지 않는다. 계정 자동 생성이나 관리자 권한 자동 부여는 이번 작업에 포함하지 않는다.

## 운영 테스트 결과

2026-12-17 15:13 KST, 운영 도메인의 `/sso-check`에서 GSSO negotiate 엔드포인트로 HTTPS 요청이 전송되고 HTTP 200이 반환되었다. 그러나 `getWebServiceKey` 단계의 업무 응답은 다음 오류였다.

```
errorcode=11010012
errormessage=전달된 에이전트 코드는 유효하지 않습니다.
```

로그인 완료 및 MFA 동작은 아직 검증하지 못했다. NETS 운영 담당자에게 발급 XML의 Agent 코드가 해당 GSSO 환경에 등록·활성화되어 있는지, 등록 종류/정책과 설정 파일이 일치하는지 확인을 요청한다. 공급사 확인 없이 XML의 코드/IP를 변경하지 않는다.

배포 시 운영에만 있는 관리자 화면과 API 변경을 보존하여 SSO 부분만 적용했다. 배포 직후 health/ready/login/SSO callback은 HTTP 200, 비인증 `/api/auth/me`는 401, 원본 `/gsso/agentconfig.xml`은 404였다. 변경 전 파일 및 frontend/dist 백업은 운영 `/data/ax_for_works/backups/gsso-20261217-061137`에 있다. 롤백 시 이 백업의 backend/main.py 및 dist를 복원하고 AX 백엔드를 재시작한다.
