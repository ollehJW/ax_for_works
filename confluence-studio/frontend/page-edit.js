import { enableDraftEditing } from './draft-editor.js';

export function setupPageEdit(el, post) {
  let page = null;
  let saved = null;
  let history = [];
  let pending = null;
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
    el('edit-source').hidden = false;
    el('edit-source').textContent = '편집 중 · ' + saved.title + ' · 버전 ' + result.version;
    el('edit-content').innerHTML = result.view;
    enableDraftEditing(el('edit-content'), page.storage, storage => {
      page.storage = storage;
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
      const result = await post('/edit/load', {url: el('edit-url').value.trim()}, signal);
      saved = {storage: result.storage, title: result.title};
      display(result);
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
  el('edit-title').addEventListener('input', () => { el('edit-status').textContent = ''; sync(); });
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
        const result = await post('/edit/revise', {...page, title: el('edit-title').value, message, history}, signal);
        display({...page, ...result});
        history = [...history, {message, reply: result.reply.slice(0, 4000)}].slice(-10);
        el('edit-message').value = '';
        el('edit-status').textContent = '';
        bubble(result.reply, 'chat-agent');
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
      const result = await post('/edit/save', {...page, title}, signal);
      const notice = '변경사항을 저장했습니다. 버전 ' + result.version;
      saved = {storage: page.storage, title};
      el('edit-title').value = title;
      try {
        const latest = await post('/edit/load', {url: result.url}, signal);
        saved = {storage: latest.storage, title: latest.title};
        display(latest);
        status.textContent = notice;
      } catch (error) {
        if (signal.aborted) return;
        page.stale = true;
        status.textContent = notice + ' 계속 편집하려면 페이지를 다시 불러와 주세요.';
      }
    });
  });

  return () => {
    pending?.abort();
    pending = null;
    busy = false;
    page = saved = null;
    history = [];
    el('edit-load').reset();
    el('edit-content').replaceChildren();
    el('edit-log').replaceChildren();
    el('edit-source').hidden = true;
    el('edit-review').hidden = true;
    el('edit-load-status').textContent = '';
    sync();
  };
}
