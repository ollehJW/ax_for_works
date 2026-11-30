import { setupMarketplace } from './marketplace.js';
const layoutTags = new Set(['table', 'tr', 'th', 'td', 'ul', 'ol', 'li', 'blockquote']);
const panelNames = { info: '정보', tip: '가이드', warning: '주의', note: '참고', panel: '패널',
  code: '코드', expand: '접기 영역', toc: '목차' };

function drawTemplate(blueprint) {
  // Older templates have section instructions but no source layout snapshot.
  const layout = blueprint.layout || blueprint.sections.flatMap(section => {
    const line = { type: 'line' };
    let body = line;
    if (/표로|표를|표 형식|테이블/.test(section.instruction)) {
      body = { type: 'table', children: ['th', 'td'].map(type => ({
        type: 'tr', children: Array.from({ length: 2 }, () => ({ type, children: [line] })),
      })) };
    } else if (/목록|리스트|글머리/.test(section.instruction)) {
      body = { type: 'ul', children: [1, 2].map(() => ({ type: 'li', children: [line] })) };
    }
    return [{ type: 'heading', level: 2, label: section.heading }, body];
  });
  let headingIndex = 0;
  function block(item) {
    const kind = item.type;
    const node = document.createElement(layoutTags.has(kind) ? kind : 'div');
    node.className = 'sheet-' + kind;
    if (kind === 'heading') {
      node.textContent = item.label || blueprint.sections[headingIndex]?.heading || '섹션 제목';
      node.classList.toggle('subheading', item.level > 2);
      headingIndex++;
    } else if (Object.hasOwn(panelNames, kind)) {
      const label = document.createElement('strong');
      label.textContent = panelNames[kind];
      node.append(label);
    } else if (kind === 'image') {
      node.textContent = '이미지';
    }
    if (kind === 'th' || kind === 'td') {
      node.colSpan = item.colspan || 1;
      node.rowSpan = item.rowspan || 1;
    }
    for (const child of item.children || []) node.append(block(child));
    return node;
  }
  return layout.map(block);
}

export function setupTemplates(el, syncWritingMode, goToLogin) {
  let templates = [];
  let source = null;
  let extracted = null;
  let request = null;
  let currentRoute = null;

  const progress = el('extract-progress');
  let elapsedTimer;
  function stopProgress() {
    clearInterval(elapsedTimer);
    if (progress.open) progress.close();
  }
  function startProgress() {
    stopProgress();
    const started = Date.now();
    el('extract-stage').textContent = '원본 페이지와 버전을 확인하고 있습니다.';
    el('extract-elapsed').textContent = '경과 시간 0초';
    elapsedTimer = setInterval(() => {
      el('extract-elapsed').textContent = '경과 시간 ' + Math.floor((Date.now() - started) / 1000) + '초';
    }, 1000);
    progress.showModal();
  }
  progress.addEventListener('cancel', event => event.preventDefault());

  const tabs = [el('layout-tab'), el('instructions-tab')];
  function selectTab(active) {
    for (const tab of tabs) {
      const selected = tab === active;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
      el(tab.getAttribute('aria-controls')).hidden = !selected;
    }
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => selectTab(tab));
    tab.addEventListener('keydown', event => {
      if (!['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) return;
      event.preventDefault();
      const next = tabs[event.key === 'Home' ? 0 : event.key === 'End' ? 1 : 1 - i];
      selectTab(next);
      next.focus();
    });
  });

  function showBlueprint(item) {
    el('blueprint').hidden = !item;
    if (!item) return;
    const { sections, styles, purpose } = item.blueprint;
    const description = el('blueprint-purpose');
    description.textContent = purpose?.trim() || '';
    description.hidden = !description.textContent;
    el('sheet-body').replaceChildren(...drawTemplate(item.blueprint));
    selectTab(tabs[0]);
    el('blueprint-sections').replaceChildren(...sections.map(section => {
      const row = document.createElement('li');
      const title = document.createElement('strong');
      title.textContent = section.heading;
      row.append(title, section.instruction);
      return row;
    }));
    el('style-heading').hidden = !styles.length;
    el('blueprint-styles').replaceChildren(...styles.map(style => {
      const row = document.createElement('li');
      row.textContent = style;
      return row;
    }));
  }

  const libraryCards = el('library-cards');
  libraryCards.addEventListener('wheel', event => {
    if (event.ctrlKey || !event.deltaY || Math.abs(event.deltaX) > Math.abs(event.deltaY)) return;
    const direction = Math.sign(event.deltaY);
    const maxScroll = libraryCards.scrollHeight - libraryCards.clientHeight;
    if (direction > 0 ? libraryCards.scrollTop >= maxScroll : libraryCards.scrollTop <= 0) return;
    event.preventDefault();
    const row = libraryCards.firstElementChild.offsetHeight + parseFloat(getComputedStyle(libraryCards).rowGap);
    libraryCards.scrollTop = (Math.round(libraryCards.scrollTop / row) + direction) * row;
  }, { passive: false });

  const marketplace = setupMarketplace(el, goToLogin, drawTemplate, showBlueprint, id => templates.some(t => t.page_id === id), item => {
    templates = [item, ...templates.filter(t => t.page_id !== item.page_id)];
    render(item.page_id);
  });

  function render(selected) {
    const picker = el('draft-template');
    const previous = picker.value;
    const options = () => templates.map(item => new Option(item.blueprint.name, item.page_id));
    picker.replaceChildren(new Option('템플릿을 선택하세요', ''), ...options());
    picker.value = selected || (templates.some(item => item.page_id === previous) ? previous : '');
    libraryCards.replaceChildren(el('new-template'), ...templates.map(item => {
      const card = el('library-card-template').content.firstElementChild.cloneNode(true);
      const { name, purpose, layout, sections } = item.blueprint;
      const link = card.querySelector('.library-link');
      link.href = '#templates/' + item.page_id;
      link.textContent = name;
      card.querySelector('.library-copy p').textContent = purpose;
      card.querySelector('.library-paper').append(...drawTemplate({
        layout: layout?.slice(0, 4), sections: sections.slice(0, 2),
      }));
      for (const button of card.querySelectorAll('[data-action]')) {
        button.setAttribute('aria-label', name + ' ' + button.title);
        button.addEventListener('click', () => {
          if (button.dataset.action === 'share') marketplace.share(item);
          else manageTemplate(item, button.dataset.action);
        });
      }
      return card;
    }));
    syncWritingMode();
  }

  async function post(path, payload, signal) {
    const response = await fetch('./api/templates/' + path, {
      method: 'POST', signal, headers: { 'Content-Type': 'application/json', 'X-Studio-Request': '1' },
      body: JSON.stringify(payload),
    });
    if (response.status === 401) goToLogin();
    if (response.ok && response.headers.get('content-type')?.includes('application/x-ndjson')) {
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = '';
      while (true) {
        const { value, done } = await reader.read();
        buffer += value || '';
        const lines = buffer.split('\n');
        buffer = lines.pop();
        for (const line of lines) {
          if (!line.trim()) continue;
          const event = JSON.parse(line);
          if (event.detail) throw new Error(event.detail);
          if (event.stage === 'analysis' && !signal.aborted) el('extract-stage').textContent = '문서 구조와 작성 지침을 추출하고 있습니다.';
          if (event.ticket) return event;
        }
        if (done) throw new Error('추출 연결이 끊겼습니다. 다시 시도해 주세요.');
      }
    }
    const result = await response.json();
    if (!response.ok || result.detail) throw new Error(result.detail || '요청을 처리하지 못했습니다.');
    return result;
  }

  const libraryDialog = el('library-dialog');
  const libraryName = el('library-name');
  const libraryConfirm = el('library-confirm');
  let editing;
  function manageTemplate(item, action) {
    const rename = action === 'rename';
    editing = { item, action };
    el('library-dialog-title').textContent = rename ? '템플릿 이름 변경' : '템플릿 삭제';
    el('library-name-field').hidden = !rename;
    libraryName.disabled = !rename;
    libraryName.value = item.blueprint.name;
    el('library-delete-message').textContent = rename ? '' : '「' + item.blueprint.name + '」 템플릿을 삭제할까요?';
    libraryConfirm.textContent = rename ? '저장' : '삭제';
    libraryConfirm.classList.toggle('danger', !rename);
    el('library-error').textContent = '';
    libraryDialog.showModal();
    if (rename) libraryName.select();
    else el('library-cancel').focus();
  }
  el('library-cancel').addEventListener('click', () => libraryDialog.close());
  libraryDialog.addEventListener('cancel', event => { if (libraryConfirm.disabled) event.preventDefault(); });
  el('library-action-form').addEventListener('submit', async event => {
    event.preventDefault();
    if (!editing || libraryConfirm.disabled) return;
    const { item, action } = editing;
    const payload = { page_id: item.page_id };
    if (action === 'rename') {
      payload.name = libraryName.value.trim();
      if (!payload.name) {
        el('library-error').textContent = '템플릿 이름을 입력해 주세요.';
        libraryName.focus();
        return;
      }
    }
    const task = new AbortController();
    request = task;
    libraryConfirm.disabled = el('library-cancel').disabled = true;
    try {
      const updated = await post(action, payload, task.signal);
      if (request !== task) return;
      templates = action === 'rename' ? templates.map(t => t.page_id === item.page_id ? updated : t)
        : templates.filter(t => t.page_id !== item.page_id);
      libraryDialog.close();
      render();
      const links = Array.from(libraryCards.querySelectorAll('.library-link'));
      (links.find(link => link.hash === '#templates/' + item.page_id) || links[0] || el('new-template')).focus();
    } catch (error) {
      if (request === task) el('library-error').textContent = error.message;
    } finally {
      libraryConfirm.disabled = el('library-cancel').disabled = false;
    }
  });

  function clearSource() {
    if (libraryDialog.open) libraryDialog.close();
    stopProgress();
    el('extract-template').hidden = false;
    extracted = null;
    el('save-template').hidden = true;
    if (el('template-name-dialog').open) el('template-name-dialog').close();
    showBlueprint(null);
    request?.abort();
    request = null;
    source = null;
    el('template-view').replaceChildren();
    el('template-preview').hidden = true;
    el('template-status').textContent = '';
  }

  async function load() {
    clearSource();
    const task = new AbortController();
    request = task;
    el('template-status').textContent = '페이지를 불러오는 중입니다.';
    try {
      const result = await post('preview', { url: el('template-url').value.trim() }, task.signal);
      if (task !== request) return;
      source = result;
      el('template-source-title').textContent = result.title;
      el('template-view').innerHTML = result.view; // Sanitized by the same renderer as draft previews.
      el('template-preview').hidden = false;
      el('extract-template').disabled = false;
      el('template-status').textContent = '';
    } catch (error) {
      if (task === request) el('template-status').textContent = error.message;
    }
  }
  el('template-source-form').addEventListener('submit', event => { event.preventDefault(); load(); });
  el('template-url').addEventListener('input', clearSource);
  el('new-template').addEventListener('click', () => { location.hash = 'templates/new'; });
  el('extract-template').addEventListener('click', async () => {
    if (!source || el('extract-template').disabled) return;
    const task = new AbortController();
    request = task;
    el('extract-template').disabled = true;
    extracted = null;
    el('save-template').hidden = true;
    showBlueprint(null);
    startProgress();
    el('template-status').textContent = '';
    try {
      const item = await post('extract', { page_id: source.page_id, version: source.version, progress: true }, task.signal);
      if (request !== task) return;
      el('extract-template').hidden = true;
      extracted = item;
      showBlueprint(item);
      el('save-template').hidden = false;
      el('template-status').textContent = '추출이 완료되었습니다.';
    } catch (error) {
      if (request === task) el('template-status').textContent = error.message;
    } finally {
      if (request === task) {
        stopProgress();
        el('extract-template').disabled = false;
        (extracted ? el('save-template') : el('extract-template')).focus();
      }
    }
  });
  const dialog = el('template-name-dialog');
  const nameInput = el('template-name');
  const confirm = el('confirm-template-save');
  el('save-template').addEventListener('click', () => {
    if (!extracted) return;
    nameInput.value = extracted.blueprint.name.slice(0, 120);
    el('template-save-error').textContent = '';
    confirm.disabled = false;
    dialog.showModal();
    nameInput.focus();
    nameInput.select();
  });
  el('cancel-template-save').addEventListener('click', () => dialog.close());
  dialog.addEventListener('cancel', event => { if (confirm.disabled) event.preventDefault(); });
  el('template-name-form').addEventListener('submit', async event => {
    event.preventDefault();
    if (!extracted || confirm.disabled) return;
    const name = nameInput.value.trim();
    if (!name) {
      el('template-save-error').textContent = '템플릿 이름을 입력해 주세요.';
      nameInput.focus();
      return;
    }
    const task = new AbortController();
    request = task;
    confirm.disabled = true;
    el('cancel-template-save').disabled = true;
    try {
      const item = await post('save', { name, ticket: extracted.ticket }, task.signal);
      if (request !== task) return;
      templates = [item, ...templates.filter(entry => entry.page_id !== item.page_id)];
      render(item.page_id);
      dialog.close();
      location.hash = 'templates';
    } catch (error) {
      if (request === task) el('template-save-error').textContent = error.message;
    } finally {
      confirm.disabled = false;
      el('cancel-template-save').disabled = false;
    }
  });
  return {
    navigate(hash) {
      if (currentRoute === hash) return;
      currentRoute = hash;
      marketplace.navigate(hash);
      clearSource();
      el('template-url').value = '';
      const creating = hash === '#templates/new';
      const item = templates.find(entry => hash === '#templates/' + entry.page_id);
      const marketDetail = /^#marketplace\/\d+$/.test(hash);
      const working = creating || !!item || marketDetail;
      el('market-detail-tools').hidden = !marketDetail;
      el('templates-title').nextElementSibling.hidden = marketDetail;
      el('template-library').hidden = working;
      el('template-workbench').hidden = !working;
      el('template-entry').hidden = !creating;
      el('templates-title').textContent = creating ? '신규 템플릿 생성' : marketDetail ? '템플릿 상세' : '템플릿 관리';
      if (item) showBlueprint(item);
    },
    reset(items) {
      currentRoute = null;
      marketplace.navigate('');
      clearSource();
      el('template-url').value = '';
      templates = items;
      render();
    },
  };
}
