import React, {useEffect, useRef, useState} from 'react';
import {authRequest} from './authApi.js';
import './permissions.css';

const api = '/admin/permissions';
export function ModeSwitch({admin, adminPath='#admin/agents'}) {
  return <div className="platform-mode" role="group" aria-label="화면 전환">
    <a href="#agents" aria-current={!admin ? 'true' : undefined}>사용자</a>
    <a href={adminPath} aria-current={admin ? 'true' : undefined}>관리자</a>
  </div>;
}

export default function Permissions() {
  const dialog = useRef(null);
  const [admins,setAdmins] = useState(null), [results,setResults] = useState(null);
  const [q,setQ] = useState(''), [field,setField] = useState('all'), [search,setSearch] = useState(null);
  const [refresh,setRefresh] = useState(0), [busy,setBusy] = useState(false), [message,setMessage] = useState('');
  useEffect(()=>{
    let alive=true;
    authRequest(api).then(data=>{if(alive)setAdmins(data)}).catch(e=>{if(alive)setMessage(e.message)});
    return ()=>{alive=false};
  },[refresh]);
  useEffect(()=>{
    if(!search)return;
    let alive=true;
    setResults(null);
    authRequest(api+'/employees?'+new URLSearchParams(search)).then(data=>{if(alive)setResults(data)}).catch(e=>{if(alive)setMessage(e.message)});
    return ()=>{alive=false};
  },[search,refresh]);
  async function add(person) {
    setBusy(true);
    try {
      await authRequest(api+'/'+encodeURIComponent(person.user_id),{method:'PUT'});
      setMessage(person.full_name+' ('+person.employee_id+') 계정에 관리자 권한을 부여했습니다.');
      dialog.current.close();
      setRefresh(n=>n+1);
    } catch(e){setMessage(e.message)} finally {setBusy(false)}
  }
  function table(rows, allowGrant) {
    return <table><thead><tr><th>이름</th><th>사번</th><th>팀명</th><th>권한</th></tr></thead><tbody>{rows.map((p,i)=><tr key={p.user_id||p.employee_id+i}><td>{p.full_name}</td><td>{p.employee_id}</td><td>{p.team||'—'}</td><td>{!p.active ? (p.user_id?'비활성 계정':'계정 등록 전') : p.is_admin ? '관리자' : allowGrant && <button disabled={busy} onClick={()=>add(p)} aria-label={p.full_name+' '+p.employee_id+' 관리자 추가'}>관리자 추가</button>}</td></tr>)}</tbody></table>;
  }
  return <section className="permission-page"><h1>Permissions</h1><p>플랫폼 관리자 권한을 관리합니다.</p>
    <p role="status">{message}</p>
    <section><div className="permission-list-heading">
      <h2>관리자 목록 {admins && <small>{admins.length}명</small>}</h2>
      <button className="permission-add" type="button" aria-haspopup="dialog" onClick={()=>{setResults(null);setSearch(null);setQ('');setMessage('');dialog.current.showModal()}}>
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M8 3v10M3 8h10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/></svg>추가
      </button>
    </div>{admins && table(admins,false)}</section>
    <dialog ref={dialog} aria-labelledby="permission-search-title"><div className="permission-dialog-title"><h2 id="permission-search-title">임직원 검색</h2><button type="button" onClick={()=>dialog.current.close()}>닫기</button></div><p role="status">{message}</p><form onSubmit={e=>{e.preventDefault();if(q.trim()){setMessage('');setSearch({field,q:q.trim(),page:1})}}}>
      <select aria-label="검색 기준" value={field} onChange={e=>setField(e.target.value)}>{Object.entries({all:'전체',team:'팀명',employee_id:'사번',full_name:'이름'}).map(([v,t])=><option key={v} value={v}>{t}</option>)}</select>
      <input type="search" aria-label="임직원 검색어" placeholder="팀명, 사번 또는 이름" maxLength={100} value={q} onChange={e=>setQ(e.target.value)}/><button disabled={!q.trim()}>검색</button></form>
      {results && (results.rows.length ? table(results.rows,true) : <p>검색 결과가 없습니다.</p>)}
      {results && (search.page>1 || results.more) && <div className="permission-pages"><button disabled={search.page===1} onClick={()=>setSearch({...search,page:search.page-1})}>이전</button> {search.page} <button disabled={!results.more} onClick={()=>setSearch({...search,page:search.page+1})}>다음</button></div>}
    </dialog>
  </section>;
}
