import React from 'react';
import { Mail, CalendarDays, FileCheck2, Newspaper, ShieldCheck, ArrowUpRight, LogOut } from 'lucide-react';
import './sso-workspace.css';
const services = [
  { id: 'mail', name: '메일', english: 'MAIL', icon: Mail, description: '받은 메일을 확인하고 새로운 소식을 주고받으세요.', action: '메일 열기', url: 'https://autowaymail.hyundai.net/' },
  { id: 'approval', name: '결재', english: 'APPROVAL', icon: FileCheck2, description: '결재할 문서와 진행 중인 결재 현황을 확인하세요.', action: '결재 열기', url: 'https://approval.hmg-corp.io/' },
  { id: 'calendar', name: '일정', english: 'CALENDAR', icon: CalendarDays, description: '나의 일정과 예정된 회의를 한눈에 확인하세요.', action: '일정 열기', url: 'https://autoway.hyundai.net/Main/Scheduler/Myschduler.aspx' },
  { id: 'board', name: '업무게시판', english: 'BOARD', icon: Newspaper, description: '새로운 업무 공지와 함께 공유할 게시글을 살펴보세요.', action: '업무게시판 열기', url: 'https://autoway.hyundai.net/board/H103/Lists/H10300008/AllItems.aspx' },
];
export default function SSOWorkspace({ userId, logoutUrl }) {
  return <div className="sso-launcher">
    <header className="sso-launcher-top"><a href="/" className="sso-launcher-brand">AX <span>for Works</span></a><span className="sso-launcher-label">업무 바로가기</span><a className="sso-launcher-back" href="/">플랫폼으로 돌아가기 <ArrowUpRight size={15}/></a></header>
    <main className="sso-launcher-main">
      <section className="sso-launcher-intro"><div><p className="sso-launcher-eyebrow">YOUR DAILY WORKSPACE</p><h1>오늘의 업무, 여기서 시작하세요.</h1><p>메일부터 업무게시판까지, 자주 쓰는 서비스를 빠르게 연결합니다.</p></div><div className="sso-launcher-auth"><ShieldCheck size={21}/><div><strong>{userId ? 'GSSO 인증 완료' : '화면 미리보기'}</strong><small>{userId ? `사용자 ${userId}` : '이 환경에서는 GSSO에 연결하지 않았습니다.'}</small></div>{logoutUrl && <a href={logoutUrl} aria-label="SSO 로그아웃"><LogOut size={18}/></a>}</div></section>
      <section className="sso-launcher-grid" aria-label="업무 서비스 바로가기">{services.map(service => { const Icon = service.icon; return <a key={service.id} className={`sso-launch-card ${service.id}`} href={service.url} target="_blank" rel="noopener noreferrer" aria-label={`${service.action} (새 탭)`}><div className="sso-launch-card-top"><span className="sso-launch-icon"><Icon size={29} strokeWidth={1.6}/></span><span className="sso-launch-number">{service.english}</span></div><h2>{service.name}</h2><p>{service.description}</p><div className="sso-launch-card-bottom"><span>{service.action}</span><span className="sso-launch-arrow"><ArrowUpRight size={21}/></span></div></a>; })}</section>
      <p className="sso-launcher-note"><ArrowUpRight size={16}/><span>각 서비스는 새 탭으로 열립니다. 해당 서비스의 로그인 상태에 따라 추가 인증이 필요할 수 있습니다.</span></p>
    </main>
  </div>;
}
