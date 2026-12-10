import AccountDialog from './AccountDialogs.jsx';
import { safeDestination } from './loginDestination.js';
import React, { useEffect, useState } from 'react';
import { Newspaper, BookOpen, ArrowRight, LockKeyhole, Loader2 } from 'lucide-react';
import { authRequest, postAuth } from './authApi';
import './auth.css';

function EditorialIntro() {
  return <section className="login-intro editorial-intro" aria-label="WIATheNews 소개">
    <img className="editorial-logo" src="/wiathenews.webp" alt="WIATheNews"/>
    <header><h1>산업 뉴스와 연구 동향을<br/>한곳에서 읽으세요.</h1></header>
    <div className="editorial-contents">
      <div><Newspaper aria-hidden="true"/><section><h2>뉴스 구독</h2><p>관심 주제를 고르고 뉴스레터로 받아보세요.</p></section></div>
      <div><BookOpen aria-hidden="true"/><section><h2>연구 동향</h2><p>화제의 논문과 분야별 특허 동향을 살펴보세요.</p></section></div>
    </div>
  </section>;
}
function Login({onLogin,notice}) {
  const [dialog,setDialog]=useState(null);
  const [employee,setEmployee]=useState('');const [password,setPassword]=useState('');const [error,setError]=useState('');const [busy,setBusy]=useState(false);
  async function submit(e){e.preventDefault();setError('');setBusy(true);try{onLogin(await postAuth('/auth/login',{employee_id:employee.trim(),password}));}catch(err){setError(err.message);}finally{setBusy(false);}}
  return <div className="auth-page"><div className="login-layout"><EditorialIntro/>
    <section className="auth-card login-card"><span className="auth-icon"><LockKeyhole size={26}/></span><h2>로그인</h2><p>사번과 비밀번호로 시작하세요.</p><form onSubmit={submit}><fieldset disabled={busy}>
      <label>사번<input autoComplete="username" autoFocus required maxLength={40} placeholder="사번을 입력하세요" value={employee} onChange={e=>setEmployee(e.target.value)}/></label>
      <label>비밀번호<input type="password" autoComplete="current-password" required maxLength={128} placeholder="비밀번호를 입력하세요" value={password} onChange={e=>setPassword(e.target.value)}/></label>
      {(error||notice)&&<p className="auth-error" role="alert">{error||notice}</p>}
      <button className="button primary auth-submit" type="submit">{busy?<Loader2 size={17} className="spin"/>:<>로그인<ArrowRight size={17}/></>}</button>
    </fieldset></form><div className="login-account-actions"><button type="button" disabled={busy} onClick={()=>setDialog('reset')}>패스워드 초기화</button><span aria-hidden="true"/><button type="button" disabled={busy} onClick={()=>setDialog('register')}>계정 생성</button></div>{dialog&&<AccountDialog mode={dialog} onClose={()=>setDialog(null)} onDone={employee=>{setEmployee(employee);setPassword('');setError('');setDialog(null);}}/>}</section></div></div>;
}
export default function AuthGate({children}) {
  const [user,setUser]=useState(null);const [loading,setLoading]=useState(true);const [notice,setNotice]=useState('');
  useEffect(()=>{
    let active=true;
    async function refresh(){try{const value=await authRequest('/auth/me');if(active){setUser(value);setNotice('');}}catch(err){if(active){if(err.status===401){setUser(null);if(window.location.pathname!=='/login')window.location.replace('/login?next='+encodeURIComponent(location.pathname+location.search+location.hash));}else setNotice(err.message);}}finally{if(active)setLoading(false);}}
    function expired(){window.location.replace('/login');setUser(null);setNotice('로그인이 만료되었습니다. 다시 로그인해 주세요.');}
    refresh();window.addEventListener('wianews-session-expired',expired);window.addEventListener('focus',refresh);
    return()=>{active=false;window.removeEventListener('wianews-session-expired',expired);window.removeEventListener('focus',refresh);};
  },[]);
  async function logout(){try{await postAuth('/auth/logout');setUser(null);setNotice('');window.location.replace('/login');}catch(err){setNotice(err.message);}}
  useEffect(()=>{
    if(!loading && user && window.location.pathname==='/login'){
      const target=safeDestination(new URLSearchParams(window.location.search).get('next'));
      window.location.replace(target.includes("#") ? target : target+window.location.hash);
    }
  },[loading,user]);
  if(loading)return <div className="auth-page"><Loader2 className="spin" size={32}/><span>로그인 확인 중</span></div>;
  if(!user)return <Login notice={notice} onLogin={value=>{setUser(value);setNotice('');}}/>;
  return <>{notice&&<div className="auth-global-error" role="alert">{notice}</div>}{children(user,logout)}</>;
}
