const sections = [
  ["뉴스 구독", [["뉴스레터 만들기","/#studio"],["뉴스레터 보관함","/#archive"],["구독 관리 · 마켓플레이스","/#schedules"]]],
  ["연구 동향", [["오늘의 화제 논문","/research/#daily"],["분야별 연구 동향","/research/#subjects"],["논문 검색","/research/#search"],["특허 동향 센싱","/research/#patents"],["논문 보관함","/research/#storage"]]],
];
class WorkspaceBrand extends HTMLElement {
  connectedCallback() { this.textContent="위아더뉴스"; }
}
customElements.define("wia-brand",WorkspaceBrand);

class WorkspaceNav extends HTMLElement {
  connectedCallback() {
    this.innerHTML="<wia-brand></wia-brand>";
    const nav=document.createElement("nav");
    for(const [label,items] of sections){
      const title=document.createElement("h2");title.textContent=label;nav.append(title);
      for(const [name,url] of items){
        const a=document.createElement("a");a.textContent=name;a.href=url;nav.append(a);
      }
    }
    this.append(nav);
    const account=document.createElement("details");
    account.className="workspace-account";
    account.innerHTML='<summary aria-label="로그인 계정"><span class="account-avatar" aria-hidden="true"></span><span class="account-copy"><strong></strong><small></small></span><span class="account-online" aria-hidden="true"></span></summary><button type="button">로그아웃</button>';
    this.append(account);
    fetch("/api/auth/me").then(response=>response.ok?response.json():null).then(user=>{
      if(!user || !account.isConnected)return;
      account.querySelector("strong").textContent=user.full_name;
      account.querySelector("small").textContent=[user.role_name,user.team_name].filter(Boolean).join(" · ");
      account.querySelector(".account-avatar").textContent=Array.from(user.full_name || user.employee_id)[0];
    }).catch(()=>{account.querySelector("strong").textContent="계정 정보";});
    account.querySelector("button").onclick=async()=>{
      const response=await fetch("/api/auth/logout",{method:"POST",headers:{"X-WiaNews-Request":"1"}});
      if(response.ok) location.replace("/login");
    };
    this.sync=()=>{const path=location.pathname+(location.hash.split("/")[0]||(location.pathname==="/"?"#studio":"#daily"));
      for(const a of nav.querySelectorAll("a")){const url=new URL(a.href);a.toggleAttribute("data-current",url.pathname+url.hash===path);}
    };
    this.sync();window.addEventListener("hashchange",this.sync);
  }
  disconnectedCallback(){window.removeEventListener("hashchange",this.sync);}
}
customElements.define("wia-navigation",WorkspaceNav);
