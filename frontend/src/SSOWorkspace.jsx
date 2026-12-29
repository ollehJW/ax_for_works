import React, { useMemo, useRef, useState } from 'react';
import { Mail, CalendarDays, FileCheck2, Newspaper, Upload, ShieldCheck, ArrowUpRight, X, Search, LogOut, FolderOpen } from 'lucide-react';
import { parseAutowayHar, mergeCaptures } from './autowayHar';
import './sso-workspace.css';
const sections = [
  { id: 'mail', label: '나의 메일', icon: Mail, description: '받은메일 목록과 열어 본 메일', url: 'https://autowaymail.hyundai.net/' },
  { id: 'calendar', label: '나의 일정', icon: CalendarDays, description: '기록된 기간의 일정과 장소', url: 'https://autoway.hyundai.net/main/' },
  { id: 'approval', label: '결재 목록', icon: FileCheck2, description: '기록된 결재함의 문서', url: 'https://approval.hmg-corp.io/' },
  { id: 'board', label: '업무게시판', icon: Newspaper, description: '기록된 게시글 목록과 본문', url: 'https://autoway.hyundai.net/board/H103/' },
];
export default function SSOWorkspace({ userId, logoutUrl, statusCode }) {
  const [tab, setTab] = useState('mail'), [captures, setCaptures] = useState([]);
  const [query, setQuery] = useState(''), [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState(false), [message, setMessage] = useState('');
  const input = useRef(null), dialog = useRef(null);
  const merged = useMemo(() => mergeCaptures(captures), [captures]);
  const section = sections.find(s => s.id === tab), Icon = section.icon;
  const rows = merged.data[tab].filter(r => `${r.title} ${r.subtitle}`.toLowerCase().includes(query.toLowerCase()));
  async function importFiles(event) {
    const files = [...event.target.files], next = []; setBusy(true); setMessage('');
    let failed = 0, skipped = 0;
    for (const f of files) {
      try {
        if (f.size > 50 * 1024 * 1024) throw new Error('oversize');
        const r = parseAutowayHar(JSON.parse(await f.text()), f.name); skipped += r.skipped;
        if (!r.captured.length) { failed++; continue; } next.push(r);
      } catch { failed++; }
    }
    setCaptures(prev => [...prev, ...next]);
    setMessage(`${next.length}개 파일을 불러왔습니다.${failed ? ` ${failed}개는 형식·용량 또는 지원하는 조회 기록을 확인해 주세요.` : ''}${skipped ? ' 일부 응답은 해석하지 못했습니다.' : ''}`);
    setBusy(false); event.target.value = '';
  }
  function openDetail(row) { setSelected(row); dialog.current.showModal(); }
  function clear() { setCaptures([]); setQuery(''); setSelected(null); dialog.current?.close(); setMessage('불러온 데이터를 비웠습니다.'); }
  return <div className="sso-lab">
    <header className="sso-top"><a href="/" className="sso-brand">AX <span>for Works</span></a><span className="sso-pill">연동 검증실</span><a className="sso-return" href="/">플랫폼으로 돌아가기 <ArrowUpRight size={15}/></a></header>
    <main className="sso-main">
      <div className="sso-heading"><div><p className="sso-eyebrow">MY WORKSPACE / CONNECTION TEST</p><h1>인증에서, 나의 업무까지.</h1><p>메일 · 일정 · 결재 · 게시판을 한곳에서 확인하는 임시 검증 화면입니다.</p></div><div className="sso-auth"><ShieldCheck size={21}/><div><strong>{userId ? 'GSSO 인증 확인' : '로컬 파일 검증'}</strong><small>{userId ? `사용자 ${userId} · 상태 코드 ${statusCode ?? '확인 중'}` : 'GSSO 인증 없이 내 파일만 확인합니다.'}</small></div>{logoutUrl && <a href={logoutUrl} aria-label="SSO 로그아웃"><LogOut size={18}/></a>}</div></div>
      <section className="sso-mail-launch"><div><strong>Autoway 메일 바로가기</strong><p>새 탭에서 메일을 엽니다. 메일 로그인 상태가 유효하면 바로 이용할 수 있습니다.</p></div><a className="sso-button primary" href="https://autowaymail.hyundai.net/" target="_blank" rel="noopener noreferrer"><Mail size={17}/>Autoway 메일 열기<ArrowUpRight size={16}/><span className="sso-sr-only"> (새 탭)</span></a></section>
      <div className="sso-status-strip"><span><i/>브라우저 인증 {userId ? '완료' : '미연결'}</span><span>서버 토큰 검증 · 연결 대기</span><span>실시간 업무 조회 · 미연결</span></div>
      <section className="sso-import" aria-labelledby="import-heading"><div><h2 id="import-heading">내 HAR로 조회 화면 검증</h2><p>파일은 이 브라우저에서만 읽습니다. 서버 전송·저장 없이, 캡처된 응답을 표시합니다.</p><small>실시간 데이터가 아닙니다. 새로고침하거나 ‘데이터 비우기’를 누르면 사라집니다. 인증 사용자와 파일 소유자의 일치는 검증하지 않습니다.</small></div><div className="sso-import-actions"><input ref={input} type="file" accept=".har,application/json" multiple onChange={importFiles} aria-label="HAR 파일 선택" hidden/><button className="sso-button primary" onClick={() => input.current.click()} disabled={busy}><Upload size={16}/>{busy ? '불러오는 중…' : 'HAR 파일 불러오기'}</button><button className="sso-button" onClick={clear} disabled={busy || !captures.length}>데이터 비우기</button></div></section>
      <p className="sso-import-message" role="status">{message || '메일·일정·결재·게시판 파일을 여러 개 선택할 수 있습니다. 파일당 최대 50MB.'}</p>
      <div className="sso-tabs" role="tablist" aria-label="업무 종류">{sections.map(s => { const TabIcon = s.icon; return <button key={s.id} role="tab" id={`tab-${s.id}`} aria-controls={`panel-${s.id}`} aria-selected={tab === s.id} onClick={() => { setTab(s.id); setQuery(''); }}><TabIcon size={20}/><span>{s.label}</span><b>{merged.captured.includes(s.id) ? merged.data[s.id].length : '—'}</b></button>; })}</div>
      <section className="sso-content" role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}><div className="sso-content-head"><div><h2>{section.label}</h2><p>{section.description} <span className="sso-data-badge">캡처 데이터</span></p></div><a href={section.url} target="_blank" rel="noopener noreferrer">원본 서비스 열기 <ArrowUpRight size={15}/></a></div>
        <label className="sso-search"><Search size={17}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="제목 또는 표시된 이름으로 검색" aria-label="기록 검색"/></label>
        {!rows.length ? <div className="sso-empty"><FolderOpen size={38}/><h3>{query ? '검색 결과가 없습니다.' : merged.captured.includes(tab) ? '캡처된 응답에 항목이 없습니다.' : `${section.label} 기록을 불러오세요.`}</h3><p>{merged.captured.includes(tab) ? '기록 시점의 응답 기준입니다. 현재 서비스의 상태와 다를 수 있습니다.' : 'HAR를 불러오면 기록된 데이터로 목록과 상세 화면을 확인할 수 있습니다.'}</p></div> : <ul className="sso-records">{rows.map((row, i) => <li key={i}><button onClick={() => openDetail(row)}><span className={`sso-record-icon ${tab}`}><Icon size={19}/></span><span className="sso-record-copy"><strong>{row.title}</strong><small>{row.subtitle || section.label}{row.date ? ` · ${row.date}` : ''}</small></span><span className="sso-record-kind">{row.kind}</span><ArrowUpRight size={16}/></button></li>)}</ul>}
      </section><p className="sso-footnote">GSSO 인증과 업무 시스템의 데이터 접근 권한은 별개입니다. 이 화면은 AX 로그인 세션을 발급하지 않습니다.</p>
    </main>
    <dialog ref={dialog} className="sso-detail" onClick={e => { if (e.target === e.currentTarget) dialog.current.close(); }}><div className="sso-detail-header"><span>캡처된 기록</span><button onClick={() => dialog.current.close()} aria-label="상세 닫기"><X size={20}/></button></div>{selected && <><h2>{selected.title}</h2><p className="sso-detail-meta">{selected.subtitle}{selected.date ? ` · ${selected.date}` : ''}{selected.end ? ` ~ ${selected.end}` : ''}</p><div className="sso-detail-body">{selected.body || (tab === 'calendar' ? '일정 제목·시간·장소를 캡처 응답에서 확인했습니다. 상세 설명은 이 기록에 없습니다.' : '이 항목에는 본문이 없습니다. 상세 페이지 응답이 포함된 HAR를 추가로 불러오세요.')}</div><footer>출처 파일: {selected.source}<br/>캡처 시각: {selected.capturedAt ? new Date(selected.capturedAt).toLocaleString('ko-KR') : '기록 없음'}</footer></>}</dialog>
  </div>;
}
