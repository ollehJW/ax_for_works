const sections = [
  ["뉴스 구독", [["뉴스레터 만들기","/#studio"],["뉴스레터 보관함","/#archive"],["구독 관리 · 마켓플레이스","/#schedules"]]],
  ["연구 동향", [["오늘의 화제 논문","/research/#daily"],["분야별 연구 동향","/research/#subjects"],["논문 검색","/research/#search"],["특허 동향 센싱","/research/#patents"],["논문 보관함","/research/#storage"]]],
];
class WorkspaceNav extends HTMLElement {
  connectedCallback() {
    this.innerHTML='<img class="workspace-logo" src="/wiathenews.webp" alt="WIATheNews">';
    const nav=document.createElement("nav");
    for(const [label,items] of sections){
      const title=document.createElement("h2");title.textContent=label;nav.append(title);
      for(const [name,url] of items){
        const a=document.createElement("a");a.textContent=name;a.href=url;nav.append(a);
      }
    }
    this.append(nav);
    const logout=document.createElement("button");
    logout.type="button";logout.textContent="로그아웃";logout.className="workspace-logout";
    logout.onclick=async()=>{const response=await fetch("/api/auth/logout",{method:"POST",headers:{"X-WiaNews-Request":"1"}});
      if(response.ok) location.replace("/login");};
    this.append(logout);
    this.sync=()=>{const path=location.pathname+(location.hash.split("/")[0]||(location.pathname==="/"?"#studio":"#daily"));
      for(const a of nav.querySelectorAll("a")){const url=new URL(a.href);a.toggleAttribute("data-current",url.pathname+url.hash===path);}
    };
    this.sync();window.addEventListener("hashchange",this.sync);
  }
  disconnectedCallback(){window.removeEventListener("hashchange",this.sync);}
}
customElements.define("wia-navigation",WorkspaceNav);
