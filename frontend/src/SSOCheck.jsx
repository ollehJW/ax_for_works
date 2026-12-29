import React, { useState } from 'react';
import SSOWorkspace from './SSOWorkspace';
import { NSSO, useNSSO, useSSOUser, useSSOUrl, useSSOStatus } from '@nets/nsso-agent-react';
import agentconfig from 'virtual:gsso-config';

function Result() {
  const user = useSSOUser();
  const urls = useSSOUrl();
  const status = useSSOStatus();
  const { error } = useNSSO();
  if (user) return <SSOWorkspace userId={user.getUserID()} logoutUrl={urls?.getLogoutFullUrl()} statusCode={status?.getCode()}/>;
  return <main className="state-panel" aria-live="polite">
    <h1>GSSO 연동 확인</h1>
    {user ? <p>SSO 인증 사용자: <strong>{user.getUserID()}</strong></p> : error ? <p role="alert">SSO 인증 초기화에 실패했습니다. 관리자에게 Agent 등록 및 설정 파일 확인을 요청해 주세요.</p> : <p>SSO 인증 상태를 확인하고 있습니다.</p>}
    {status && typeof status.getCode() === 'number' && <p>인증 상태 코드: {status.getCode()}</p>}
    <p>이 화면은 SSO 연결 테스트용입니다. AX 플랫폼 로그인은 아직 전환되지 않았습니다.</p>
    {user && urls && <a className="primary" href={urls.getLogoutFullUrl()}>SSO 로그아웃</a>}
    <a href="/">플랫폼으로 돌아가기</a>
  </main>;
}

export default function SSOCheck() {
  const [localPreview, setLocalPreview] = useState(false);
  if (!agentconfig && localPreview) return <SSOWorkspace/>;
  if (!agentconfig) return <main className="state-panel"><h1>GSSO 연동 확인</h1><p>이 환경에는 SSO 테스트 설정이 적용되지 않았습니다.</p><button className="primary" onClick={() => setLocalPreview(true)}>HAR 조회 화면 검증</button><a href="/">플랫폼으로 돌아가기</a></main>;
  if (window.location.origin !== 'https://axforwork.wia.co.kr') return <main className="state-panel"><h1>GSSO 연동 확인</h1><p>등록된 운영 도메인에서 테스트해 주세요.</p><a href="https://axforwork.wia.co.kr/sso-check">운영 SSO 테스트</a></main>;
  return <NSSO.Provider agentconfig={agentconfig} signatureValidation={true}><NSSO.Router><Result/></NSSO.Router></NSSO.Provider>;
}
