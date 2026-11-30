export function setupMarketplace(el, goToLogin, drawTemplate, addCopy) {
  const dialog = el('market-dialog');
  const confirm = el('market-confirm');
  const cancel = el('market-cancel');
  const date = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'long', timeZone: 'Asia/Seoul' });
  let current;
  let pageRequest;
  let dialogRequest;

  async function post(path, payload, signal) {
    const response = await fetch('./api/marketplace/' + path, {
      method: 'POST', signal, headers: { 'Content-Type': 'application/json', 'X-Studio-Request': '1' },
      body: JSON.stringify(payload),
    });
    if (response.status === 401) goToLogin();
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || '요청을 처리하지 못했습니다.');
    return data;
  }
  function element(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  }
  function button(label, fn) {
    const node = element('button', label);
    node.type = 'button';
    node.addEventListener('click', fn);
    return node;
  }
  function metadata(item) {
    return [item.publisher_name, item.publisher_position || '직급 미지정', item.publisher_team || '팀 미지정',
      date.format(new Date(item.published_at))].join(' · ');
  }
  async function load(notice = '') {
    pageRequest?.abort();
    const request = new AbortController();
    pageRequest = request;
    el('market-status').textContent = notice || '템플릿을 불러오는 중입니다.';
    try {
      const items = await post('list', {}, request.signal);
      if (request.signal.aborted) return;
      const mine = items.filter(item => item.mine);
      el('market-mine').replaceChildren(...mine.map(item => {
        const row = document.createElement('li');
        const withdraw = button('공유 해지', () => open('withdraw', item));
        withdraw.className = 'withdraw-button';
        withdraw.setAttribute('aria-label', item.name + ' 공유 해지');
        row.append(button(item.name, () => open('preview', item)), element('small', metadata(item)), withdraw);
        return row;
      }));
      if (!mine.length) el('market-mine').append(element('li', '등록한 템플릿이 없습니다.'));
      el('market-all').replaceChildren(...items.map(item => {
        const card = el('market-card-template').content.firstElementChild.cloneNode(true);
        const title = card.querySelector('.library-link');
        title.textContent = item.name;
        title.addEventListener('click', () => open('preview', item));
        card.querySelector('.library-copy p').textContent = item.purpose;
        card.querySelector('.library-paper').append(...drawTemplate({
          layout: item.layout?.length ? item.layout : null, sections: item.sections || [],
        }));
        card.querySelector('.publisher').textContent = item.publisher_name;
        card.querySelector('.position').textContent = item.publisher_position || '직급 미지정';
        card.querySelector('.team').textContent = item.publisher_team || '팀 미지정';
        const registered = card.querySelector('time');
        registered.dateTime = item.published_at;
        registered.textContent = '등록 ' + date.format(new Date(item.published_at));
        return card;
      }));
      if (!items.length) el('market-all').append(element('p', '공유된 템플릿이 없습니다.'));
      el('market-status').textContent = notice;
    } catch (error) {
      if (!request.signal.aborted) el('market-status').replaceChildren(error.message, button('다시 시도', () => load()));
    }
  }
  async function open(action, item) {
    dialogRequest?.abort();
    const request = new AbortController();
    dialogRequest = request;
    current = { action, item };
    dialog.dataset.action = action;
    const share = action === 'share';
    const preview = action === 'preview';
    const blueprint = share ? item.blueprint : item;
    el('market-dialog-title').textContent = blueprint.name;
    el('market-message').textContent = share ? '다른 사용자는 지금 보이는 양식과 작성 지침을 내 템플릿에 추가할 수 있습니다.'
      : preview ? metadata(item) : '공유를 해지할까요? 이미 추가한 사람의 템플릿은 계속 사용할 수 있습니다.';
    el('market-purpose').textContent = action === 'withdraw' ? '' : blueprint.purpose;
    const design = el('market-design');
    design.hidden = !share;
    design.replaceChildren(...(share ? drawTemplate(blueprint) : []));
    el('market-error').textContent = '';
    cancel.textContent = preview ? '닫기' : '취소';
    cancel.disabled = false;
    confirm.hidden = preview && item.mine;
    confirm.disabled = preview;
    confirm.textContent = share ? '마켓플레이스에 공유' : preview ? '내 템플릿에 추가' : '공유 해지';
    dialog.showModal();
    if (preview) {
      try {
        const result = await post('preview', { id: item.id }, request.signal);
        if (request.signal.aborted) return;
        design.replaceChildren(...drawTemplate(result.blueprint));
        design.hidden = false;
        confirm.disabled = false;
      } catch (error) {
        if (!request.signal.aborted) el('market-error').textContent = error.message;
      }
    }
  }
  cancel.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => { if (!dialog.open) dialogRequest?.abort(); });
  dialog.addEventListener('cancel', event => { if (cancel.disabled) event.preventDefault(); });
  confirm.addEventListener('click', async () => {
    if (confirm.disabled || !current) return;
    const { action, item } = current;
    const request = dialogRequest;
    confirm.disabled = cancel.disabled = true;
    try {
      const share = action === 'share';
      const result = await post(action === 'preview' ? 'copy' : action,
        share ? { page_id: item.page_id } : { id: item.id }, request.signal);
      if (request.signal.aborted) return;
      dialog.close();
      if (action === 'withdraw') {
        load('공유를 해지했습니다.');
      } else if (action === 'preview') {
        addCopy(result);
        el('market-status').textContent = 'My Templates에 추가했습니다.';
      }
    } catch (error) {
      if (!request.signal.aborted) el('market-error').textContent = error.message;
    } finally {
      if (request === dialogRequest) confirm.disabled = cancel.disabled = false;
    }
  });
  return {
    share: item => open('share', item),
    navigate(hash) {
      pageRequest?.abort();
      dialogRequest?.abort();
      if (dialog.open) dialog.close();
      el('market-mine').replaceChildren();
      el('market-all').replaceChildren();
      if (hash === '#marketplace') load();
    },
  };
}
