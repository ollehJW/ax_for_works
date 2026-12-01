const pages = {overview:'운영 현황', work:'페이지 작업', tokens:'토큰 사용량', templates:'템플릿 현황'};
const number = value => Number(value ?? 0).toLocaleString('ko-KR');
const dateTime = new Intl.DateTimeFormat('ko-KR', {dateStyle:'medium', timeStyle:'short', timeZone:'Asia/Seoul'});
const day = new Intl.DateTimeFormat('sv-SE', {timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit'});
const kind = value => value === 'create' ? '페이지 작성' : '페이지 편집';

function node(tag, text, cls) {
  const item = document.createElement(tag);
  if (text != null) item.textContent = text;
  if (cls) item.className = cls;
  return item;
}

export function setupAdmin(el, post) {
  let current = '', offset = 0, request, timer;
  const results = el('admin-results'), status = el('admin-status');
  const range = el('admin-range'), start = el('admin-start'), end = el('admin-end');
  const state = el('admin-state'), type = el('admin-kind'), search = el('admin-query');

  function preset() {
    const custom = range.value === 'custom';
    start.disabled = end.disabled = !custom;
    if (custom) return;
    const today = day.format(new Date());
    end.value = today;
    const from = new Date(today + 'T00:00:00Z');
    from.setUTCDate(from.getUTCDate() - Number(range.value) + 1);
    start.value = from.toISOString().slice(0,10);
  }
  preset();

  function panel(title) {
    const section = node('section', null, 'admin-panel');
    section.append(node('h2', title));
    results.append(section);
    return section;
  }
  function metrics(cards) {
    const grid = node('div', null, 'admin-metrics');
    for (const [label, value, action] of cards) {
      const card = node(action ? 'button' : 'div', null, 'admin-metric');
      card.append(node('span', label), node('strong', number(value)));
      if (action) card.addEventListener('click', action);
      grid.append(card);
    }
    results.append(grid);
  }
  function table(title, headings, rows) {
    const section = panel(title);
    if (!rows.length) { section.append(node('p','표시할 기록이 없습니다.')); return; }
    const t = node('table'), head = t.createTHead().insertRow();
    headings.forEach(label => head.append(node('th',label)));
    const body = t.createTBody();
    for (const values of rows) {
      const row = body.insertRow();
      for (const value of values) {
        const td = row.insertCell();
        if (value instanceof Node) td.append(value);
        else td.textContent = value ?? '—';
      }
    }
    section.append(t);
  }
  function chart(title, rows, series) {
    const section = panel(title);
    if (!rows.length) { section.append(node('p','선택한 기간의 기록이 없습니다.')); return; }
    const chart = node('div',null,'admin-chart');
    let max = 1;
    for (const row of rows) for (const [key] of series) max = Math.max(max,Number(row[key]));
    for (const row of rows) {
      for (const [key,label] of series) {
        const track = node('div',null,'admin-bar'), bar = node('meter');
        bar.max = max; bar.value = Number(row[key]); bar.setAttribute('aria-label',row.day + ' ' + label);
        track.append(node('time',row.day),bar,node('span',label + ' ' + number(row[key])));
        chart.append(track);
      }
    }
    section.append(chart);
  }

  function openCompleted(workKind) {
    state.querySelector('[value=completed]').checked = true; type.value = workKind; search.value = '';
    location.hash = 'admin/work';
  }
  function overview(data) {
    const sum = key => data.daily.reduce((total,row)=>total+Number(row[key]),0);
    metrics([['활성 사용자',data.users],['신규 발행',sum('created'),()=>openCompleted('create')],
      ['편집 저장',sum('edited'),()=>openCompleted('edit')],['실패 작업',data.failures]]);
    chart('일별 작업 완료', data.daily, [['created','신규 발행'],['edited','편집 저장']]);
    table('최근 실패·중단 작업',['시각','작업자','기능','결과','응답 코드','처리 시간'],
      data.issues.map(r=>[dateTime.format(new Date(r.started_at)),r.person,r.action,r.outcome==='error'?'실패':'중단',r.http_status,number(r.duration_ms)+' ms']));
  }
  function work(data) {
    for (const name of ['pending','completed']) el('admin-'+name+'-count').textContent = number(data.counts[name]);
    const completed = state.querySelector(':checked').value === 'completed', timeLabel = completed ? '완료 시각' : '최근 수정';
    const headings = ['제목','작업 유형','작업자','팀',timeLabel];
    const rows = data.rows.map(r=>{
      const fields = [r.title || '제목 없음',kind(r.kind),r.person,r.team || '—',dateTime.format(new Date(r.at))];
      const link = node('button',fields[0]);
      link.addEventListener('click',()=>{
        const dialog = el('admin-detail'), dl = dialog.querySelector('dl');
        el('admin-detail-title').textContent = fields[0];
        dl.replaceChildren();
        for (const [i,label] of headings.entries()) if (i) dl.append(node('dt',label),node('dd',fields[i]));
        dl.append(node('dt','수정 대화'),node('dd',number(r.chat_count)+'회'));
        dialog.showModal();
      });
      return [link,...fields.slice(1)];
    });
    table(completed?'완료한 작업':'현재 미완료 작업',headings,rows);
  }
  function tokens(data) {
    const s = data.summary;
    metrics([['총 토큰',s.total],['입력 토큰',s.input],['출력 토큰',s.output],['호출 수',s.calls]]);
    chart('일별 토큰 사용량',data.daily,[['total','토큰']]);
    table('사용량 상세',['구분','호출','입력','출력','총 토큰','호출당 평균 출력¹'],
      data.groups.map(r=>[r.label,number(r.calls),number(r.input),number(r.output),number(r.total),r.average==null?'—':number(r.average)]));
    results.append(node('small','¹ 출력 토큰이 기록된 호출 기준'));
  }
  function templates(data) {
    metrics([['기간 내 등록된 공유 템플릿',data.shared],['해당 템플릿을 가져간 사용자',data.users]]);
    table('현재 공유 중인 템플릿',['템플릿명','등록자','팀','등록일','가져간 사용자'],
      data.rows.map(r=>[r.name,r.publisher_name,r.publisher_team || '—',day.format(new Date(r.published_at)),number(r.imports)]));
  }

  async function refresh() {
    if (!current) return;
    clearTimeout(timer);
    request?.abort();
    const controller = new AbortController(); request = controller;
    const view = current;
    const pending = view === 'work' && state.querySelector(':checked').value === 'pending';
    el('admin-period').disabled = pending;
    el('admin-period-note').hidden = !pending;
    el('admin-pager').hidden = true;
    results.replaceChildren();
    const datesValid = start.value && end.value && start.value <= end.value;
    if (!pending && !datesValid) { status.textContent = '시작일과 종료일을 확인해 주세요.'; return; }
    const today = day.format(new Date());
    const query = {start:datesValid?start.value:today,end:datesValid?end.value:today};
    if (view==='work') Object.assign(query,{state:state.querySelector(':checked').value,kind:type.value,search:search.value.trim(),offset});
    if (view==='templates') Object.assign(query,{sort:el('admin-sort').value,offset});
    if (view==='tokens') query.group=el('admin-group').querySelector(':checked').value;
    status.textContent = '운영 데이터를 불러오는 중입니다.';
    try {
      const data = await post('/admin/'+view,query,controller.signal);
      if (controller.signal.aborted) return;
      status.textContent = '';
      ({overview,work,tokens,templates})[view](data);
      if (view==='work' || view==='templates') {
        el('admin-pager').hidden = !offset && !data.more;
        el('admin-prev').disabled = !offset; el('admin-next').disabled = !data.more;
        el('admin-page-num').textContent = (offset/50+1)+' 페이지';
      }
    } catch (error) { if (!controller.signal.aborted) status.textContent = error.message; }
  }
  const first = ()=>{ offset=0; refresh(); };
  range.addEventListener('change',()=>{ preset(); first(); });
  for (const ctrl of [start,end,state,type,el('admin-sort'),el('admin-group')]) ctrl.addEventListener('change',first);
  search.addEventListener('input',()=>{ clearTimeout(timer); timer=setTimeout(first,250); });
  el('admin-refresh').addEventListener('click',refresh);
  el('admin-next').addEventListener('click',()=>{offset+=50; refresh();});
  el('admin-prev').addEventListener('click',()=>{offset=Math.max(0,offset-50); refresh();});
  const buttons = el('admin-menu').querySelectorAll('button');
  for (const btn of buttons) btn.addEventListener('click',()=>{ location.hash='admin/'+btn.dataset.admin; });
  function reset() {
    clearTimeout(timer); request?.abort(); current=''; results.replaceChildren();
    el('admin-detail').close(); el('admin-detail-title').textContent=''; el('admin-detail').querySelector('dl').replaceChildren();
  }
  return {reset, navigate(allowed, hash) {
    const match = allowed && /^#admin\/(overview|work|tokens|templates)$/.exec(hash);
    if (!match) { reset(); return ''; }
    current = match[1]; offset = 0;
    for (const btn of buttons) {
      if (btn.dataset.admin===current) btn.setAttribute('aria-current','page');
      else btn.removeAttribute('aria-current');
    }
    el('admin-title').textContent = pages[current];
    el('admin-work-filter').hidden = current!=='work';
    el('admin-template-filter').hidden = current!=='templates';
    el('admin-token-filter').hidden = current!=='tokens';
    refresh();
    return pages[current];
  }};
}
