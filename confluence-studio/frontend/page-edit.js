import { enableDraftEditing } from './draft-editor.js';

export function setupPageEdit(el, post) {
  let page = null;
  let saved = null;
  let history = [];
  let work = null;
  let timer = null;
  let pending = null;

  function createWork(id = crypto.randomUUID(), version = 0) {
    return {id, version, queue: Promise.resolve(), dirty: false};
  }

  function changed() {
    work ??= createWork();
    work.dirty = true;
    clearTimeout(timer);
    timer = setTimeout(() => flush().catch(error => { el('edit-status').textContent = error.message; }), 450);
  }

  function flush() {
    clearTimeout(timer);
    timer = null;
    const current = work;
    if (!current?.dirty) return current?.queue || Promise.resolve();
    const snapshot = {kind: 'edit', target_id: page.page_id, target_version: page.version,
      title: el('edit-title').value, storage: page.storage, chat: history.slice()};
    current.dirty = false;
    const save = async () => {
      const result = await post('/draft/history/save', {page_id: current.id, kind: 'edit',
        version: current.version, snapshot});
      current.version = result.version;
    };
    current.queue = current.queue.catch(() => {}).then(save).catch(error => {
      current.dirty = true;
      throw error;
    });
    return current.queue;
  }
  let busy = false;

  function sync() {
    const dirty = page && (page.storage !== saved.storage || el('edit-title').value !== saved.title);
    el('edit-load').querySelector('button').disabled = busy;
    el('edit-url').disabled = busy;
    el('edit-title').disabled = busy || !!page?.stale;
    el('edit-content').inert = busy || !!page?.stale;
    el('edit-message').disabled = busy;
    el('edit-send').disabled = busy || !page || page.stale || !el('edit-message').value.trim();
    el('edit-save').disabled = busy || !dirty || page.stale || !el('edit-title').value.trim();
    return dirty;
  }

  function display(result) {
    page = {page_id: result.page_id, version: result.version, storage: result.storage};
    el('edit-title').value = result.title;
    el('edit-content').innerHTML = result.view;
    enableDraftEditing(el('edit-content'), page.storage, storage => {
      page.storage = storage;
      changed();
      el('edit-status').textContent = '';
      sync();
    });
    el('edit-review').hidden = false;
  }

  async function run(status, initial, action) {
    if (busy) return;
    const controller = new AbortController();
    pending = controller;
    busy = true;
    sync();
    status.textContent = initial;
    try {
      await action(controller.signal);
    } catch (error) {
      if (!controller.signal.aborted) status.textContent = error.message;
    } finally {
      if (pending === controller) {
        busy = false;
        pending = null;
        sync();
      }
    }
  }

  el('edit-load').addEventListener('submit', event => {
    event.preventDefault();
    if (sync() && !window.confirm('저장하지 않은 변경사항이 있습니다. 페이지를 다시 불러올까요?')) return;
    const status = el('edit-load-status');
    run(status, '페이지를 불러오는 중입니다.', async signal => {
      await flush();
      const result = await post('/edit/load', {url: el('edit-url').value.trim()}, signal);
      saved = {storage: result.storage, title: result.title};
      display(result);
      work = null;
      history = [];
      el('edit-log').replaceChildren();
      el('edit-message').value = '';
      el('edit-chat-status').textContent = '';
      el('edit-status').textContent = '';
      status.textContent = '';
    });
  });

  function bubble(value, className) {
    const entry = document.createElement('p');
    entry.className = className;
    entry.textContent = value;
    el('edit-log').append(entry);
    entry.scrollIntoView({block: 'nearest'});
    return entry;
  }

  el('edit-message').addEventListener('input', sync);
  el('edit-title').addEventListener('input', () => { changed(); el('edit-status').textContent = ''; sync(); });
  el('edit-message').addEventListener('keydown', event => {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    if (!event.repeat && !el('edit-send').disabled) el('edit-chat').requestSubmit();
  });
  el('edit-chat').addEventListener('submit', event => {
    event.preventDefault();
    if (el('edit-send').disabled) return;
    const message = el('edit-message').value.trim();
    run(el('edit-chat-status'), '', async signal => {
      const user = bubble(message, 'chat-user');
      const typing = bubble('', 'chat-agent chat-typing');
      typing.setAttribute('aria-label', '답변 생성 중');
      typing.append(...Array.from({length: 3}, () => document.createElement('span')));
      try {
        const result = await post('/edit/revise', {...page, title: el('edit-title').value, message, history: history.slice(-10)}, signal);
        display({...page, ...result});
        history.push({message, reply: result.reply.slice(0, 4000)});
        changed();
        el('edit-message').value = '';
        el('edit-status').textContent = '';
        bubble(result.reply, 'chat-agent');
        await flush().catch(error => { el('edit-status').textContent = error.message; });
      } catch (error) {
        user.remove();
        throw error;
      } finally {
        typing.remove();
      }
    });
  });
  el('edit-save').addEventListener('click', () => {
    if (el('edit-save').disabled) return;
    const status = el('edit-status');
    run(status, 'Confluence에 변경사항을 저장하고 있습니다.', async signal => {
      const title = el('edit-title').value.trim();
      await flush();
      const result = await post('/draft/history/publish', {kind: 'edit', page_id: work.id, version: work.version}, signal);
      work = null;
      history = [];
      el('edit-log').replaceChildren();
      status.textContent = '';
      if (!el('edit-page').hidden) el('edit-saved-dialog').showModal();
      saved = {storage: page.storage, title};
      el('edit-title').value = title;
      try {
        const latest = await post('/edit/load', {url: result.url}, signal);
        saved = {storage: latest.storage, title: latest.title};
        display(latest);
      } catch (error) {
        if (signal.aborted) return;
        page.stale = true;
        status.textContent = '계속 편집하려면 페이지를 다시 불러와 주세요.';
      }
    });
  });

  el('edit-review').addEventListener('focusout', () => {
    if (timer) flush().catch(error => { el('edit-status').textContent = error.message; });
  });

  async function resume(row) {
    if (busy) throw new Error('진행 중인 페이지 편집 요청이 있습니다.');
    await flush();
    const data = row.snapshot;
    const body = {page_id: data.target_id, version: data.target_version, title: data.title, storage: data.storage};
    const result = await post('/edit/resume', {...body, title: body.title || '제목 없는 페이지'});
    if (location.hash !== '#history') return;
    saved = {storage: result.original_storage, title: result.original_title};
    work = createWork(row.page_id, row.version);
    history = data.chat || [];
    el('edit-url').value = result.url;
    el('edit-log').replaceChildren();
    el('edit-message').value = '';
    el('edit-load-status').textContent = '';
    el('edit-chat-status').textContent = '';
    el('edit-status').textContent = '';
    display({...body, view: result.view});
    for (const turn of history) { bubble(turn.message, 'chat-user'); bubble(turn.reply, 'chat-agent'); }
    sync();
    location.hash = 'edit';
  }

  function reset() {
    el('edit-saved-dialog').close();
    clearTimeout(timer);
    work = null;
    pending?.abort();
    pending = null;
    busy = false;
    page = saved = null;
    history = [];
    el('edit-load').reset();
    el('edit-content').replaceChildren();
    el('edit-log').replaceChildren();
    el('edit-review').hidden = true;
    el('edit-load-status').textContent = '';
    sync();
  }
  return {reset, resume, flush, forget(id) { if (work?.id === id) reset(); }};
}
