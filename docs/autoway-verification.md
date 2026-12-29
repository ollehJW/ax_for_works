# GSSO / Autoway 임시 조회 검증

운영 진입점: `https://axforwork.wia.co.kr/sso-check`

GSSO React Agent 인증이 완료되면 업무 검증 화면을 표시한다. 표시되는 사용자 ID는 브라우저 Agent의 인증 결과이며 FastAPI 세션을 발급하지 않는다.

## 현재 구현

- 메일, 일정, 결재, 업무게시판 탭과 제목/이름 검색, 상세 팝업.
- 사용자가 선택한 HAR 파일의 응답을 브라우저 메모리에서만 파싱. 다중 파일 선택, 파일당 50MB 제한.
- 인증 쿠키, 헤더, 요청 본문, 쿼리 인증값은 조회 요청에 사용하지 않는다.
- 원본 HTML을 실행하거나 화면에 삽입하지 않는다. inert template에서 구조를 읽고 본문은 텍스트로 표시한다. 이미지/첨부파일은 다운로드하지 않는다.
- 새로고침 또는 데이터 비우기로 기록 제거. localStorage/서버/로그에 기록하지 않는다.
- 개발의 미설정 빌드에서는 ‘HAR 조회 화면 검증’ 버튼으로 로컬 파서를 확인할 수 있다. 이 모드는 인증 성공으로 표시하지 않는다.

## 응답 형식

| 항목 | 조회 경로 | 파싱 |
|---|---|---|
| 메일 목록 | autowaymail /WebMail/Mail/List.aspx | HTML .m-list__item |
| 메일 상세 | autowaymail /WebMail/Controls/MailWebService.asmx/GetMailItem | JSON d 안의 XML MailItem |
| 일정 | autoway /Main/Scheduler/SchdulerRead.aspx/GetScheduler | JSON d 안의 배열 |
| 결재 목록 | approval.hmg-corp.io /box/online/api/v1/personal/get | JSON data.content |
| 게시판 목록 | autoway /board/.../inplview.aspx | HTML 게시글 링크 |
| 게시판 상세 | autoway /board/.../DispForm.aspx | HTML 제목 및 .p-detail-board__content |

## 한계

실시간 조회가 아니다. 현재 로그인한 사용자와 캡처 파일의 소유자 일치는 검증하지 않는다. 여러 시점의 파일을 합치면 과거 기록도 함께 표시된다. 동일한 표시 내용을 가진 행은 중복 제거하지만 제목만으로 목록/상세를 연결하지 않는다. 탭 건수는 화면에 추출된 항목 수이며 원본 시스템 전체 건수가 아니다.

결재 샘플은 빈 배열만 제공되었으므로 실제 결재 문서 항목의 필드 매핑은 미검증이다. 목록에서 열린 상세 기록만 본문을 볼 수 있다. HTML 구조가 바뀌면 파서를 수정해야 한다.

실시간 연동에는 사용자별 Autoway/메일/결재 시스템의 공식 인증 및 조회 권한 연결이 필요하다. 브라우저 사용자 ID만 신뢰하여 서버가 데이터를 조회하도록 구현하지 않았다.

## 검증

- 합성 HAR 기반 Playwright: 4개 탭, 상세 본문, 검색, 빈 응답, 잘못된 파일, 새로고침 초기화.
- 스크립트가 포함된 본문 실행 차단, 외부 이미지 요청 없음, 쿠키값 화면 노출 없음.
- 제공 HAR를 로컬 브라우저에서 읽어 추출 건수만 확인: 메일 51, 일정 20, 결재 0, 게시판 30. 개인정보는 테스트 소스·스크린샷·Git에 포함하지 않음.
- 실제 GSSO 계정으로 인증 후 화면 진입은 사용자가 최종 확인해야 함.
