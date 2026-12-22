import React, {useRef, useState} from 'react';
import {CheckCircle2, Clock3, Download, ExternalLink, Eye, EyeOff, FileText, KeyRound, Link2, RotateCw, Unlink, UserRound} from 'lucide-react';
import './CloudSettings.css';

export default function CloudSettings({settings, form, update, loading, testing, disconnecting,
  error, message, guide, connect, check, disconnect}) {
  const [visible, setVisible] = useState(false);
  const confirmation = useRef(null);
  const linked = settings?.is_connected;
  const account = settings?.setting;
  const busy = testing || disconnecting;
  const checked = account?.last_tested_at?.slice(0, 16).replace('T', ' ');
  return <div className="wm-cloud">
    <div className="wm-cloud-head">
      <div className="wm-cloud-icon"><Link2 size={24}/></div>
      <h3>{linked ? '연동 정보' : '계정 연결'}</h3>
      {!loading && <span className={linked ? 'linked' : ''}>{linked && <CheckCircle2 size={14}/>}{linked ? '연동 완료' : '미연동'}</span>}
      <a href={guide} download="Confluence Cloud API 토큰 발급 가이드.pdf"><Download size={16}/>API 토큰 발급 가이드 <small>PDF</small></a>
    </div>
    {error && <p className="error-box" role="alert">{error}</p>}
    {message && <p className="account-message" role="status">{message}</p>}
    {loading ? <p role="status">연동 상태를 확인하고 있습니다.</p> : linked ? <>
      <dl>
        <div><dt><UserRound size={17}/>Atlassian 계정</dt><dd>{account.email}</dd></div>
        <div><dt><FileText size={17}/>회의록 상위 페이지</dt><dd>
          <a href={account.page_url} target="_blank" rel="noreferrer">{account.page_url}<ExternalLink size={15}/></a>
        </dd></div>
        <div><dt><Clock3 size={17}/>마지막 연동 확인</dt><dd>{checked || '—'}</dd></div>
      </dl>
      <div className="wm-cloud-actions">
        <button className="remove" disabled={busy} onClick={()=>confirmation.current.showModal()}><Unlink size={16}/>{disconnecting ? '해제 중' : '연동 해제'}</button>
        <button className="confirm" disabled={busy} onClick={check}><RotateCw className={testing ? 'rotating' : ''} size={16}/>{testing ? '확인 중' : '연동 체크'}</button>
      </div>
      <dialog ref={confirmation} aria-labelledby="wm-unlink">
        <h3 id="wm-unlink">Confluence Cloud 연동을 해제할까요?</h3>
        <p>WiaMeet에 저장된 API 토큰과 발행 위치가 삭제됩니다. 다시 연결하려면 두 정보를 새로 입력해야 합니다.</p>
        <div className="wm-cloud-actions">
          <button onClick={()=>confirmation.current.close()}>취소</button>
          <button className="danger" onClick={()=>{confirmation.current.close(); disconnect();}}>연동 해제</button>
        </div>
      </dialog>
    </> : <form onSubmit={connect}>
      <label>회의록 상위 페이지 URL
        <input type="url" required value={form.page_url} onChange={e=>update('page_url',e.target.value)} placeholder="https://hmgwia.atlassian.net/wiki/spaces/SPACE/pages/123456"/>
      </label>
      <label>Atlassian 계정 이메일
        <input type="email" required autoComplete="email" placeholder="name@hyundai-wia.com" value={form.email} onChange={e=>update('email',e.target.value)}/>
      </label>
      <div>
        <label htmlFor="wm-cloud-token">Cloud API 토큰</label>
        <div className="wm-cloud-secret">
          <input id="wm-cloud-token" type={visible ? 'text' : 'password'} required value={form.token} onChange={e=>update('token',e.target.value)} placeholder="발급받은 API 토큰을 입력하세요" autoComplete="off"/>
          <button type="button" onClick={()=>setVisible(!visible)} aria-label={visible ? 'API 토큰 숨기기' : 'API 토큰 보기'}>{visible ? <EyeOff size={17}/> : <Eye size={17}/>}</button>
        </div>
      </div>
      <div className="wm-cloud-actions">
        <a href="https://id.atlassian.com/manage-profile/security/api-tokens" target="_blank" rel="noreferrer"><KeyRound size={16}/>Atlassian API 토큰 발급<ExternalLink size={14}/></a>
        <button className="confirm" type="submit" disabled={busy}>{testing ? <RotateCw className="rotating" size={16}/> : <Link2 size={17}/>}{testing ? '확인 중' : '연동하기'}</button>
      </div>
    </form>}
  </div>;
}
