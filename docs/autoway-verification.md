# GSSO 업무 바로가기

운영 진입점: `https://axforwork.wia.co.kr/sso-check`

GSSO React Agent 인증 후 메일·결재·일정·업무게시판 카드 4개를 표시한다. 각 카드는 `target="_blank" rel="noopener noreferrer"`로 원본 서비스를 새 탭에서 연다.

| 서비스 | URL |
|---|---|
| 메일 | https://autowaymail.hyundai.net/ |
| 결재 | https://approval.hmg-corp.io/ |
| 일정 | https://autoway.hyundai.net/Main/Scheduler/Myschduler.aspx |
| 업무게시판 | https://autoway.hyundai.net/board/H103/Lists/H10300008/AllItems.aspx |

일정 주소는 제공된 HAR에서 확인한 화면 경로다. 결재는 서비스 진입점을 사용한다. 각 서비스의 로그인 세션과 접근 권한에 따라 추가 인증이 필요할 수 있다.

요청 범위에 맞춰 HAR 가져오기·데이터 조회 화면과 브라우저 파서를 제거했다. 이 페이지는 업무 데이터를 가져오거나 AX 로그인 세션을 발급하지 않는다. 미설정 개발 환경의 ‘바로가기 화면 미리보기’는 인증 완료로 표시하지 않는다.

빌드 및 Playwright에서 바로가기 URL, 새 탭·opener 차단 설정, 파일 입력 제거와 GSSO 콜백 회귀를 확인한다.
