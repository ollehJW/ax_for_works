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
    const { sections, styles } = item.blueprint;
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

  function render(selected) {
    const picker = el('draft-template');
    const previous = picker.value;
    const options = () => templates.map(item => new Option(item.blueprint.name, item.page_id));
    picker.replaceChildren(new Option('템플릿을 선택하세요', ''), ...options());
    picker.value = selected || previous || '';
    el('library-cards').replaceChildren(el('new-template'), ...templates.map(item => {
      const card = document.createElement('button');
      card.type = 'button';
      const name = document.createElement('strong');
      name.textContent = item.blueprint.name;
      const purpose = document.createElement('span');
      purpose.textContent = item.blueprint.purpose;
      card.append(name, purpose);
      card.addEventListener('click', () => { location.hash = 'templates/' + item.page_id; });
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

  function clearSource() {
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
      showBlueprint(item);
      extracted = null;
      el('save-template').hidden = true;
      dialog.close();
      el('template-status').textContent = 'My Templates에 저장했습니다.';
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
      clearSource();
      el('template-url').value = '';
      const creating = hash === '#templates/new';
      const item = templates.find(entry => hash === '#templates/' + entry.page_id);
      const working = creating || !!item;
      el('template-library').hidden = working;
      el('template-workbench').hidden = !working;
      el('template-entry').hidden = !creating;
      el('templates-title').textContent = creating ? '신규 템플릿 생성' : '템플릿 관리';
      if (item) showBlueprint(item);
    },
    reset(items) {
      currentRoute = null;
      clearSource();
      el('template-url').value = '';
      templates = items;
      render();
    },
  };
}
