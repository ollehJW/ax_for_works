import { enableDraftEditing } from './draft-editor.js';
import { setupAdmin } from './admin.js';
import { setupPageEdit } from './page-edit.js';
import { setupTemplates } from './templates.js';

const el = id => document.getElementById(id);
const form = el('token-form');
const field = el('token');
const visibility = el('visibility');
const message = el('message');

function notice(text, error = false) {
  message.textContent = text;
  message.classList.toggle('error', error);
}
function reveal(visible) {
  field.type = visible ? 'text' : 'password';
  visibility.textContent = visible ? '숨기기' : '표시';
  visibility.setAttribute('aria-label', visible ? '토큰 숨기기' : '토큰 표시');
  visibility.setAttribute('aria-pressed', String(visible));
}
let optionalConnection = false;
let isAdmin = false;
function screen(state, result = {}) {
  const adminWorkspace = state === 'admin_workspace';
  const connected = state === 'connected' || adminWorkspace;
  isAdmin = adminWorkspace || result.is_admin === true;
  if (!connected) admin.reset();
  if (connected && isAdmin && !location.hash) history.replaceState(null, '', '#admin/overview');
  if (state === 'loading' || state === 'connected') optionalConnection = false;
  if (adminWorkspace) optionalConnection = true;
  el('return-workspace').disabled = false;
  el('connect-account').hidden = !adminWorkspace;
  el('return-workspace').hidden = !optionalConnection || connected;
  el('setup').hidden = connected;
  el('workspace').hidden = !connected;
  document.title = connected ? '페이지 작성 · Confluence Studio' : '계정 연결 · Confluence Studio';
  field.value = '';
  reveal(false);
  if (el('space-dialog').open) el('space-dialog').close();
  templateLibrary.reset(connected ? result.templates || [] : []);
  resetDraft();
  pageEditor.reset();
  lastView = '';
  if (connected) {
    showWorkspacePage();
    loadPlatformAccount();
    clearSources();
    spaces = result.spaces || [];
    renderSpaces();
    renderSpacePicker();
    el('space-form').reset();
    el('space-status').textContent = '';
    return;
  }
  form.hidden = !['missing', 'invalid'].includes(state);
  el('retry').hidden = state !== 'error';
  field.setAttribute('aria-invalid', String(state === 'invalid'));
  el('form-title').textContent = ({
    invalid: 'Confluence Cloud 계정 다시 연결',
  })[state] || 'Confluence Cloud 계정 연결';
  el('description').textContent = ({
    error: '연결 상태를 확인하지 못했습니다.',
    loading: '저장된 연결 정보를 확인하고 있습니다.',
  })[state] || 'Atlassian 계정 이메일과 API 토큰을 입력하세요.';
  notice(state === 'invalid' ? '기존 토큰이 만료되었거나 유효하지 않습니다.'

    : result.detail || '', state === 'invalid' || state === 'error');
}
let busy = false;
async function check(save = false) {
  if (busy) return;
  const token = save ? field.value.trim() : '';
  if (save && !token) {
    notice('API 토큰을 입력해 주세요.', true);
    field.setAttribute('aria-invalid', 'true');
    field.focus();
    return;
  }
  busy = true;
  if (save) {
    field.value = '';
    reveal(false);
    el('submit').disabled = true;
    el('return-workspace').disabled = true;
    field.disabled = true;
    notice('Confluence 사용자 정보를 확인하고 있습니다.');
  } else {
    screen('loading');
  }
  try {
    const response = await fetch('./api/connection', save ? {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Studio-Request': '1' },
      body: JSON.stringify({ email: el('cloud-email').value.trim(), token }), cache: 'no-store',
    } : { cache: 'no-store' });
    const result = await response.json().catch(() => ({}));
    if (response.ok) screen(result.state, result);
    else if (response.status === 401 || (!save && response.status === 403)) {
      goToLogin();
    } else if (save && response.status === 422) {
      screen('invalid');
      notice(result.detail || '새 토큰을 입력해 주세요.', true);
    } else screen('error', result);
  } catch {
    screen('error', { detail: '서비스에 연결할 수 없습니다. 잠시 후 다시 확인해 주세요.' });
  } finally {
    busy = false;
    field.disabled = false;
    el('submit').disabled = false;
  }
}
visibility.addEventListener('click', () => reveal(field.type === 'password'));
field.addEventListener('input', () => {
  notice('');
  field.setAttribute('aria-invalid', 'false');
});
form.addEventListener('submit', event => { event.preventDefault(); check(true); });
el('connect-account').addEventListener('click', () => { screen('missing'); field.focus(); });
el('return-workspace').addEventListener('click', () => check());
el('retry').addEventListener('click', () => check());
window.addEventListener('pagehide', () => { field.value = ''; reveal(false); });
window.addEventListener('pageshow', () => check());

let spaces = [];
function renderSpaces() {
  el('spaces-empty').hidden = spaces.length > 0;
  const list = el('space-list');
  list.tabIndex = spaces.length > 5 ? 0 : -1;
  list.replaceChildren(...spaces.map(space => {
    const item = document.createElement('li');
    const name = document.createElement('strong');
    name.textContent = space.name;
    const key = document.createElement('small');
    key.textContent = space.space_key;
    item.title = space.name + ' (' + space.space_key + ')';
    item.append(name, key);
    return item;
  }));
}
el('space-list').addEventListener('wheel', event => {
  const list = event.currentTarget;
  if (event.ctrlKey || !event.deltaY || list.scrollHeight <= list.clientHeight) return;
  event.preventDefault();
  const rowHeight = list.firstElementChild.offsetHeight;
  list.scrollTop = (Math.round(list.scrollTop / rowHeight) + Math.sign(event.deltaY)) * rowHeight;
}, { passive: false });
let lastView = '';
function showWorkspacePage() {
  const adminView = admin.navigate(isAdmin, location.hash);
  el('admin-page').hidden = !adminView;
  el('admin-menu').hidden = !adminView;
  el('user-menu').hidden = !!adminView;
  el('workspace-switch').hidden = !isAdmin;
  [...el('workspace-switch').children].forEach((link, index) => link.setAttribute('aria-current', String(index === Number(Boolean(adminView)))));
  const templates = /^#templates(?:\/|$)/.test(location.hash);
  templateLibrary.navigate(location.hash);
  const marketDetail = /^#marketplace\/\d+$/.test(location.hash);
  const market = marketDetail || location.hash === '#marketplace';
  const history = location.hash === '#history';
  const edit = location.hash === '#edit';
  el('edit-page').hidden = !edit;
  el('history-page').hidden = !history;
  if (history) loadWorkHistory();
  el('compose-page').hidden = !!adminView || templates || market || history || edit;
  el('templates-page').hidden = !templates && !marketDetail;
  el('market-page').hidden = !market || marketDetail;
  if (adminView) {
    el('breadcrumb-menu').textContent = adminView;
    document.title = adminView + ' · Confluence Studio';
    lastView = '';
    return;
  }
  const active = el(edit ? 'edit-menu' : history ? 'history-menu' : market ? 'market-menu' : templates ? 'templates-menu' : 'compose-menu');
  for (const id of ['compose-menu','edit-menu','templates-menu','market-menu','history-menu']) el(id).removeAttribute('aria-current');
  active.setAttribute('aria-current', 'page');
  const view = edit ? 'edit' : history ? 'history' : market ? 'marketplace' : templates ? 'templates' : 'compose';
  if (view !== lastView) {
    lastView = view;
    fetch('./api/activity/view', { method: 'POST', headers: { 'Content-Type':'application/json', 'X-Studio-Request':'1' },
      body: JSON.stringify({page:view}) }).catch(() => {});
  }
  el('breadcrumb-menu').textContent = active.textContent;
  document.title = active.textContent + ' · Confluence Studio';
}
window.addEventListener('hashchange', () => {
  if (!el('workspace').hidden) showWorkspacePage();
});
el('compose-menu').addEventListener('click', () => {
  if (published) {
    resetDraft();
    clearSources();
    renderSpacePicker();
  }
  if (el('compose-page').hidden) location.hash = 'compose';
  else el('workspace-title').focus();
});
el('edit-menu').addEventListener('click', () => { location.hash = 'edit'; });
el('history-menu').addEventListener('click', () => { location.hash = 'history'; });
el('market-menu').addEventListener('click', () => { location.hash = 'marketplace'; });
el('templates-menu').addEventListener('click', () => { location.hash = 'templates'; });
el('create-template').addEventListener('click', () => {
  location.hash = 'templates/new';
  el('templates-menu').focus();
});
let spaceRequest;
const cloudSpaces = el('cloud-spaces');
const spaceKey = el('space-key');
async function loadCloudSpaces(cursor = null) {
  spaceRequest?.abort();
  const request = new AbortController();
  spaceRequest = request;
  const status = el('cloud-list-status');
  const more = el('cloud-more');
  more.hidden = true;
  more.textContent = '더 보기';
  cloudSpaces.disabled = true;
  if (!cursor) cloudSpaces.replaceChildren(new Option('스페이스 선택', ''));
  status.textContent = 'Cloud 스페이스를 불러오는 중입니다.';
  try {
    const data = await studioPost('/spaces/list', {cursor}, request.signal);
    if (request.signal.aborted) return;
    for (const space of data.spaces) {
      cloudSpaces.add(new Option(space.name + ' · ' + space.key, space.key));
    }
    status.textContent = cloudSpaces.length > 1 ? '' : '조회 가능한 스페이스가 없습니다.';
    more.hidden = !data.cursor;
    more.onclick = () => loadCloudSpaces(data.cursor);
  } catch (error) {
    if (request.signal.aborted) return;
    status.textContent = error.message;
    more.textContent = '다시 시도';
    more.hidden = false;
    more.onclick = () => loadCloudSpaces(cursor);
  } finally {
    if (!request.signal.aborted) cloudSpaces.disabled = cloudSpaces.length < 2;
  }
}
cloudSpaces.onchange = () => { spaceKey.value = cloudSpaces.value; };
spaceKey.oninput = () => { cloudSpaces.value = ''; };
el('open-space').addEventListener('click', () => {
  el('space-status').textContent = '';
  el('space-dialog').showModal();
  spaceKey.focus();
  loadCloudSpaces();
});
el('close-space').addEventListener('click', () => el('space-dialog').close());
el('space-dialog').addEventListener('close', () => {
  spaceRequest?.abort();
  el('space-form').reset();
});
el('space-form').addEventListener('submit', async event => {
  event.preventDefault();
  const button = event.submitter || el('space-form').querySelector('button');
  if (button.disabled) return;
  button.disabled = true;
  el('space-status').textContent = '접근 권한을 확인하고 있습니다.';
  try {
    const response = await fetch('./api/spaces', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Studio-Request': '1' },
      body: JSON.stringify({ space_key: el('space-key').value.trim() }),
    });
    if (response.status === 401 || response.status === 409) {
      await check();
      return;
    }
    const result = await response.json();
    if (!response.ok) {
      el('space-status').textContent = result.detail || '스페이스 등록에 실패했습니다.';
      return;
    }
    spaces = spaces.filter(space => space.space_key !== result.space_key);
    spaces.push(result);
    spaces.sort((a, b) => a.name.localeCompare(b.name, 'ko'));
    const picker = el('compose-space');
    const selected = picker.value;
    renderSpaces();
    renderSpacePicker();
    if (!el('space-dialog').open) {
      picker.value = selected;
      showSelectedSpaceName();
      return;
    }
    picker.value = result.space_key;
    picker.dispatchEvent(new Event('change'));
    el('space-dialog').close();
    picker.focus();
  } catch {
    el('space-status').textContent = '서비스에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.';
  } finally {
    button.disabled = false;
  }
});

function showSelectedSpaceName() {
  const picker = el('compose-space');
  el('selected-space-name').textContent = spaces.find(space => space.space_key === picker.value)?.name
    ?? picker.selectedOptions[0]?.textContent ?? '';
}
function renderSpacePicker() {
  el('compose-space').replaceChildren(
    new Option(spaces.length ? '스페이스를 선택하세요' : '먼저 스페이스를 등록하세요', ''),
    ...spaces.map(space => {
      const option = new Option('', space.space_key);
      const key = document.createElement('small');
      key.textContent = space.space_key;
      option.append(document.createTextNode(space.name + ' '), key);
      return option;
    }),
  );
  el('compose-space').disabled = !spaces.length;
  showSelectedSpaceName();
}

function pageNode(page, spaceKey) {
  const node = document.createElement('div');
  node.className = 'page-node';
  const row = document.createElement('div');
  row.className = 'page-row';
  const label = document.createElement('label');
  const radio = document.createElement('input');
  radio.type = 'radio';
  radio.name = 'parent-page';
  radio.value = page.id;
  label.append(document.createTextNode(page.title), radio);
  row.append(label);
  node.append(row);
  if (page.has_children === false) {
    row.classList.add('tree-leaf');
    return node;
  }
  const toggle = document.createElement('button');
  toggle.type = 'button';
  toggle.className = 'tree-toggle';
  toggle.setAttribute('aria-label', page.title + ' 하위 페이지');
  toggle.setAttribute('aria-expanded', 'false');
  const children = document.createElement('div');
  children.className = 'page-children';
  children.hidden = true;
  row.prepend(toggle);
  node.append(children);
  toggle.addEventListener('click', () => {
    children.hidden = !children.hidden;
    toggle.setAttribute('aria-expanded', String(!children.hidden));
    if (!children.hidden && !children.childElementCount) loadBranch(children, spaceKey, page.id);
  });
  return node;
}

async function loadBranch(container, spaceKey, parentId = null, start = 0) {
  const status = document.createElement('p');
  status.setAttribute('role', 'status');
  status.textContent = '페이지를 불러오는 중입니다.';
  container.append(status);
  function action(label, offset) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.addEventListener('click', () => {
      button.remove();
      status.remove();
      loadBranch(container, spaceKey, parentId, offset);
    });
    container.append(button);
  }
  try {
    const response = await fetch('./api/pages', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Studio-Request': '1' },
      body: JSON.stringify({ space_key: spaceKey, parent_id: parentId, start }),
    });
    if (!container.isConnected) return;
    if (response.status === 401 || response.status === 409) {
      await check();
      return;
    }
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || '페이지 조회에 실패했습니다.');
    if (!data.pages.length && data.next_start && data.next_start !== start) {
      status.remove();
      return loadBranch(container, spaceKey, parentId, data.next_start);
    }
    if (parentId && !container.querySelector('.page-node') && !data.pages.length && data.next_start == null) {
      const row = container.previousElementSibling;
      const toggle = row.querySelector('.tree-toggle');
      if (document.activeElement === toggle) row.querySelector('input').focus();
      toggle.remove();
      row.classList.add('tree-leaf');
      container.remove();
      return;
    }
    if (data.pages.length || container.querySelector('.page-node')) status.remove();
    else status.textContent = '표시할 페이지가 없습니다.';
    for (const page of data.pages) container.append(pageNode(page, spaceKey));
    if (data.next_start != null) action('더 보기', data.next_start);
  } catch (error) {
    status.textContent = error instanceof TypeError ? '서비스에 연결할 수 없습니다.' : error.message;
    action('다시 시도', start);
  }
}
el('compose-space').addEventListener('change', event => {
  const key = event.target.value;
  showSelectedSpaceName();
  const root = document.createElement('div');
  el('page-tree').replaceChildren(root);
  updatePublish();
  el('tree-panel').hidden = !key;
  if (key) loadBranch(root, key);
});

function goToLogin() {
  window.location.replace(window.location.pathname.startsWith('/confluencestudio/')
    ? '/login?next=%2Fconfluencestudio%2Fagent' : '/login');
}

async function loadPlatformAccount() {
  const name = el('account-name');
  const team = el('account-team');
  name.textContent = '계정 확인 중';
  team.textContent = '';
  try {
    const response = await fetch('/api/auth/me', { cache: 'no-store' });
    if (response.status === 401) return goToLogin();
    if (!response.ok) throw new Error();
    const user = await response.json();
    name.textContent = name.title = user.full_name || '사용자';
    team.textContent = team.title = user.team_name && user.team_name !== '미지정' ? user.team_name : '소속 팀 미지정';
  } catch {
    name.textContent = '계정 정보를 불러오지 못했습니다.';
  }
}

el('logout').addEventListener('click', async () => {
  el('logout').disabled = true;
  el('logout-status').textContent = '';
  try {
    const response = await fetch('/api/auth/logout', {
      method: 'POST', headers: { 'X-AX-Request': '1', 'Content-Type': 'application/json' }, body: '{}',
    });
    if (!response.ok && response.status !== 401) throw new Error();
    goToLogin();
  } catch {
    el('logout-status').textContent = '로그아웃하지 못했습니다. 다시 시도해 주세요.';
    el('logout').disabled = false;
  }
});

const sourceFormats = [
  { name: 'Word', extensions: ['docx'], recommended: true, note: '문서에 넣은 그림과 스크린샷을 페이지 작성에 활용할 수 있습니다.' },
  { name: 'Markdown', extensions: ['md'], recommended: true, note: '이미지의 설명과 출처 URL을 페이지 작성에 활용합니다.' },
  { name: 'PDF', extensions: ['pdf'], recommended: true, note: 'PDF의 사진과 스크린샷을 페이지 작성에 활용할 수 있습니다.' },
  { name: 'Power Point', extensions: ['pptx'], note: '슬라이드에 넣은 그림과 스크린샷을 페이지 작성에 활용할 수 있습니다.' },
  { name: 'HTML', extensions: ['html', 'htm'], note: '이미지의 설명과 출처 URL을 페이지 작성에 활용합니다. 동적 애니메이션이나 클릭·필터 동작은 Confluence 페이지에 그대로 옮기기 어렵습니다.' },
  { name: 'Excel', extensions: ['xlsx'], note: '시트에 넣은 그림을 페이지 작성에 활용할 수 있습니다. 셀 데이터로 만든 차트는 별도 처리가 필요할 수 있습니다.' },
];
function formatLabel(format) {
  return format.name + ' (.' + format.extensions[0] + ')';
}
let sourceFile = null;
const sourceInput = el('source-input');
sourceInput.accept = sourceFormats.flatMap(format => format.extensions.map(ext => '.' + ext)).join(',');

function showFormat(format) {
  for (const button of el('source-formats').children) {
    button.setAttribute('aria-pressed', String(button.dataset.format === format?.extensions[0]));
  }
  el('source-zone').hidden = !format;
  el('source-warning').hidden = !format;
  el('source-warning').querySelector('p').textContent = format ? formatLabel(format) + ' · ' + format.note : '';
}

function clearSources() {
  sourceFile = null;
  sourceInput.value = '';
  el('source-error').textContent = '';
  el('source-name').textContent = '';
  el('source-files').hidden = true;
  el('source-drop').hidden = false;
  showFormat(null);
}

el('source-remove').addEventListener('click', () => {
  const selected = el('source-formats').querySelector('[aria-pressed="true"]');
  clearSources();
  selected?.focus();
});
el('source-replace').addEventListener('click', () => sourceInput.click());
for (const format of sourceFormats) {
  const button = document.createElement('button');
  button.type = 'button';
  const icon = document.createElement('img');
  icon.className = 'format-icon';
  icon.src = './icons/' + format.extensions[0] + '.svg';
  icon.alt = '';
  const caption = document.createElement('span');
  caption.className = 'format-caption';
  const name = document.createElement('strong');
  name.textContent = format.name;
  const extension = document.createElement('span');
  extension.textContent = '(.' + format.extensions[0] + ')';
  caption.append(name, extension);
  button.append(icon, caption);
  button.setAttribute('aria-controls', 'source-zone source-warning');
  button.title = format.extensions.map(ext => '.' + ext).join(', ') + ' 이미지 활용 안내';
  button.dataset.format = format.extensions[0];
  button.setAttribute('aria-pressed', 'false');
  if (format.recommended) {
    const badge = document.createElement('small');
    badge.textContent = '추천';
    caption.append(badge);
  }
  button.addEventListener('click', () => showFormat(format));
  el('source-formats').append(button);
}
function attachSource(files) {
  if (!files.length) return;
  if (files.length > 1) {
    el('source-error').textContent = '문서 한 개만 첨부할 수 있습니다.';
    return;
  }
  const file = files[0];
  const ext = /\.([^.]+)$/.exec(file.name)?.[1].toLowerCase();
  const format = sourceFormats.find(item => item.extensions.includes(ext));
  if (!format) {
    el('source-error').textContent = '지원하지 않는 형식 · ' + file.name;
    return;
  }
  sourceFile = file;
  el('source-name').textContent = sourceFile.name;
  el('source-name').title = sourceFile.name;
  el('source-type').textContent = ext.toUpperCase();
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  let size = file.size;
  let unit = 0;
  while (size >= 1000 && unit < units.length - 1) {
    size /= 1000;
    unit++;
  }
  el('source-meta').textContent = '첨부됨 · ' + size.toLocaleString('ko-KR', { maximumFractionDigits: 1 }) + ' ' + units[unit];
  el('source-remove').setAttribute('aria-label', sourceFile.name + ' 삭제');
  el('source-files').hidden = false;
  el('source-drop').hidden = true;
  el('source-error').textContent = '';
  showFormat(format);
}
sourceInput.addEventListener('change', () => {
  attachSource(sourceInput.files);
  sourceInput.value = '';
});
const drop = el('source-zone');
el('source-drop').addEventListener('click', () => sourceInput.click());
drop.addEventListener('dragover', event => { event.preventDefault(); drop.classList.add('dragging'); });
drop.addEventListener('dragleave', () => drop.classList.remove('dragging'));
drop.addEventListener('drop', event => {
  event.preventDefault();
  drop.classList.remove('dragging');
  attachSource(event.dataTransfer.files);
});

let generation = null;
let rendering = null;
let draftImages = new Map();
let draftStorage = '';
let bodyHasContent = true;
let publishing = null;
let published = false;
let titleConflict = null;
let revision = null;
let chatHistory = [];
function showStep(step) {
  el('compose-setup').hidden = step !== 1;
  el('compose-review').hidden = step !== 2;
  el('compose-publish').hidden = step !== 3;
  const steps = ['step-one', 'step-two', 'step-three'];
  steps.forEach((id, index) => {
    const button = el(id);
    button.classList.toggle('step-complete', index + 1 < step);
    if (index + 1 === step) button.setAttribute('aria-current', 'step');
    else button.removeAttribute('aria-current');
  });
  if (step === 3) {
    el('publish-heading').focus();
  }
}
el('step-one').addEventListener('click', () => showStep(1));
el('step-two').addEventListener('click', () => showStep(2));
el('step-three').addEventListener('click', () => showStep(3));
function updatePublish() {
  const hasParent = !!document.querySelector('[name="parent-page"]:checked');
  const busy = !!(publishing || generation || revision || rendering);
  el('view-content').inert = busy || published;
  const validBody = bodyHasContent && draftStorage.length <= 100000;
  el('step-one').disabled = busy || published;
  el('step-two').disabled = published || busy || !draftStorage || !hasParent;
  const canConfirm = !busy && draftStorage && el('compose-space').value && hasParent && el('draft-title').value.trim();
  el('step-three').disabled = !published || busy;
  el('compose-setup').disabled = busy;
  el('generate-draft').disabled = busy || (el('template-mode').checked && !el('draft-template').value);
  el('draft-title').disabled = busy || published;
  el('chat-message').disabled = busy || published;
  el('chat-send').disabled = busy || published || !validBody || !el('chat-message').value.trim();
  const button = el('publish-draft');
  const duplicate = titleConflict?.space === el('compose-space').value && titleConflict.title === el('draft-title').value.trim();
  el('title-warning').textContent = duplicate ? titleConflict.message : '';
  el('draft-title').setAttribute('aria-invalid', String(duplicate));
  button.disabled = !canConfirm || published || !validBody || duplicate;
  button.title = !hasParent ? '작성할 상위 페이지를 선택하세요.' : '';
}
function syncWritingMode() {
  el('template-field').hidden = !el('template-mode').checked;
  const picker = el('draft-template');
  const hasTemplates = Array.from(picker.options).some(option => option.value);
  picker.disabled = !hasTemplates;
  el('template-picker').hidden = !hasTemplates;
  el('template-empty').hidden = hasTemplates;
  const enabled = el('use-prompt').checked;
  el('draft-request').hidden = !enabled;
  el('draft-request').disabled = !enabled;
  updatePublish();
}
function makeTemplateListRoom(event) {
  const picker = event.currentTarget;
  requestAnimationFrame(() => {
    if (!picker.matches(':open')) return;
    const listHeight = Math.min(262, innerHeight * 0.45, picker.options.length * 42 + 10);
    if (innerHeight - picker.getBoundingClientRect().bottom < listHeight + 5) {
      picker.scrollIntoView({ block: 'center', behavior: 'instant' });
    }
  });
}
el('draft-template').addEventListener('pointerdown', makeTemplateListRoom);
el('draft-template').addEventListener('keydown', makeTemplateListRoom);
el('draft-template').addEventListener('change', updatePublish);
document.querySelector('.writing-modes').addEventListener('change', syncWritingMode);

function resetChat() {
  chatHistory = [];
  el('chat-log').replaceChildren();
  el('chat-message').value = '';
  el('chat-status').textContent = '';
}
function resetDraft() {
  titleConflict = null;
  clearTimeout(titleSaveTimer);
  activeWork = null;
  el('work-status').textContent = '';
  revision?.abort();
  revision = null;
  resetChat();
  showStep(1);
  el('compose-space').replaceChildren();
  el('tree-panel').hidden = true;
  el('page-tree').replaceChildren();
  el('free-mode').checked = true;
  syncWritingMode();
  publishing = null;
  published = false;
  draftStorage = '';
  bodyHasContent = true;
  el('publish-status').replaceChildren();
  if (el('draft-progress').open) el('draft-progress').close();
  el('publish-progress').close();
  generation?.abort();
  rendering?.abort();
  generation = rendering = null;
  draftImages.clear();
  for (const id of ['draft-request', 'draft-title']) el(id).value = '';
  el('draft-status').textContent = '';
  el('preview-status').textContent = '초안을 생성하면 문서가 여기에 표시됩니다.';
  el('view-content').replaceChildren();
  el('draft-view').hidden = true;
  updatePublish();
}
function filePayload(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('첨부 자료를 읽을 수 없습니다.'));
    reader.onload = () => resolve({ name: file.name, data: reader.result.split(',')[1] });
    reader.readAsDataURL(file);
  });
}
function draftPost(path, body, signal, onResponse) {
  return studioPost('/draft' + path, body, signal, onResponse);
}
async function studioPost(path, body, signal, onResponse) {
  const response = await fetch('./api' + path, {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json', 'X-Studio-Request': '1' },
    body: JSON.stringify(body),
  });
  if (response.status === 401) { goToLogin(); throw new Error('플랫폼 로그인이 필요합니다.'); }
  if (response.ok && !signal?.aborted) onResponse?.();
  const data = await response.json().catch(() => ({}));
  if (!response.ok || data.detail) {
    const error = new Error(data.detail?.message || data.detail || '요청을 처리하지 못했습니다. 다시 시도해 주세요.');
    error.code = data.detail?.code;
    throw error;
  }
  return data;
}
async function previewDraft(storage = draftStorage, images = draftImages) {
  rendering?.abort();
  const request = new AbortController();
  rendering = request;
  updatePublish();
  el('draft-view').hidden = true;
  el('preview-status').textContent = 'Confluence에서 미리보기를 불러오는 중입니다.';
  try {
    const result = await draftPost('/preview', {
      storage, image_names: [...images.keys()], parent_id: document.querySelector('[name="parent-page"]:checked')?.value || null,
    }, request.signal);
    if (request.signal.aborted) return;
    draftStorage = result.storage || storage;
    bodyHasContent = true;
    draftImages = images;
    for (const image of result.formulas || []) draftImages.set(image.name, image);
    for (const name of draftImages.keys()) {
      if (name.startsWith('math-') && !draftStorage.includes(name)) draftImages.delete(name);
    }
    // The server removes active content and all external references before returning rendered HTML.
    el('view-content').innerHTML = result.view;
    for (const slot of el('view-content').querySelectorAll('[data-studio-image]')) {
      const image = draftImages.get(slot.dataset.studioImage);
      if (!image) continue;
      const img = document.createElement('img');
      img.alt = image.latex || (image.locations || []).join(', ') + ' 이미지';
      if (image.latex) img.title = image.latex;
      img.src = 'data:image/' + (image.name.endsWith('.jpg') ? 'jpeg' : 'png') + ';base64,' + image.data;
      slot.replaceWith(img);
    }
    enableDraftEditing(el('view-content'), draftStorage, (storage, hasContent) => {
      bodyHasContent = hasContent;
      draftStorage = storage;
      updatePublish();
      scheduleWorkSave();
    });
    el('draft-view').hidden = false;
    el('preview-status').textContent = '';
    return true;
  } catch (error) {
    if (!request.signal.aborted) {
      el('preview-status').textContent = error.message;
      el('draft-view').hidden = !el('view-content').childElementCount;
    }
    return false;
  } finally {
    if (rendering === request) {
      rendering = null;
      updatePublish();
    }
  }
}
el('draft-progress').addEventListener('cancel', event => event.preventDefault());
el('generate-draft').addEventListener('click', async () => {
  const instructions = el('use-prompt').checked ? el('draft-request').value.trim() : '';
  const file = sourceFile;
  if (!document.querySelector('[name="parent-page"]:checked')) {
    el('draft-status').textContent = '스페이스와 상위 페이지를 선택해 주세요.';
    return;
  }
  const templateId = el('template-mode').checked ? el('draft-template').value : null;
  if (!instructions && !file && !templateId) { el('draft-status').textContent = '자료를 첨부하거나 작성 방식 프롬프트를 입력해 주세요.'; return; }
  if (file && file.size > 8 * 1024 * 1024) { el('draft-status').textContent = '8 MB 이하의 문서를 첨부해 주세요.'; return; }
  const request = new AbortController();
  generation = request;
  updatePublish();
  el('draft-status').textContent = '초안을 작성하고 있습니다.';
  try {
    const stage = el('draft-stage');
    stage.textContent = '작성 자료를 준비하고 있습니다.';
    el('draft-progress').showModal();
    const source = file ? await filePayload(file) : null;
    if (request.signal.aborted) return;
    stage.textContent = '작성 요청을 전달하고 있습니다.';
    const draft = await draftPost('', { instructions, source, template_id: templateId }, request.signal, () => {
      stage.textContent = '요청한 내용으로 초안을 작성하고 있습니다.';
    });
    if (request.signal.aborted) return;
    draftImages = new Map((draft.images || []).map(image => [image.name, image]));
    el('draft-title').value = draft.title.slice(0, 255);
    draftStorage = draft.storage;
    bodyHasContent = true;
    activeWork = { id: crypto.randomUUID(), version: 0, saving: Promise.resolve() };
    published = false;
    clearTimeout(titleSaveTimer);
    titleSaveTimer = null;
    resetChat();
    el('publish-status').replaceChildren();
    el('view-content').replaceChildren();
    showStep(2);
    el('draft-status').textContent = '초안을 작성했습니다.';
    stage.textContent = 'Confluence 미리보기를 불러오고 있습니다.';
    await saveWork();
    if (request.signal.aborted) return;
    await previewDraft();
  } catch (error) {
    if (!request.signal.aborted) {
      el('draft-status').textContent = error.message;
      el('preview-status').textContent = '';
    }
  } finally {
    if (generation === request) {
      if (el('draft-progress').open) el('draft-progress').close();
      generation = null;
      updatePublish();
    }
  }
});
function chatBubble(text, user = false) {
  const entry = document.createElement('p');
  entry.className = user ? 'chat-user' : 'chat-agent';
  entry.textContent = text;
  el('chat-log').append(entry);
  entry.scrollIntoView({ block: 'nearest' });
  return entry;
}
el('chat-message').addEventListener('input', updatePublish);
el('chat-message').addEventListener('keydown', event => {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  if (!event.repeat && !el('chat-send').disabled) el('chat-form').requestSubmit();
});
el('chat-form').addEventListener('submit', async event => {
  event.preventDefault();
  if (el('chat-send').disabled) return;
  const message = el('chat-message').value.trim();
  const request = new AbortController();
  revision = request;
  const entry = chatBubble(message, true);
  el('chat-message').value = '';
  el('chat-status').textContent = '';
  const pending = chatBubble('');
  pending.classList.add('chat-typing');
  pending.setAttribute('role', 'status');
  pending.setAttribute('aria-label', '답변 생성 중');
  pending.append(...Array.from({ length: 3 }, () => document.createElement('span')));
  pending.scrollIntoView({ block: 'nearest' });
  updatePublish();
  try {
    const result = await draftPost('/revise', {
      message, history: chatHistory.slice(-10), title: el('draft-title').value, storage: draftStorage,
      image_names: [...draftImages.keys()],
    }, request.signal);
    if (request.signal.aborted) return;
    const assets = new Map(draftImages);
    for (const image of result.formulas) assets.set(image.name, image);
    const used = new Map(result.image_names.map(name => [name, assets.get(name)]));
    if (!await previewDraft(result.storage, used)) throw new Error('수정된 문서를 표시하지 못했습니다. 다시 보내 주세요.');
    if (request.signal.aborted) return;
    el('draft-title').value = result.title;
    chatHistory.push({ message, reply: result.reply.slice(0, 4000) });
    pending.remove();
    chatBubble(result.reply);
    await saveWork();
    el('chat-status').textContent = '';
  } catch (error) {
    if (!request.signal.aborted) {
      entry.remove();
      el('chat-message').value = message;
      el('chat-status').textContent = error.message;
    }
  } finally {
    pending.remove();
    if (revision === request) {
      revision = null;
      updatePublish();
      el('chat-message').focus();
    }
  }
});
el('page-tree').addEventListener('change', updatePublish);
let activeWork = null;
let titleSaveTimer;
let historyLoad = 0;
const workDate = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' });

function saveWork() {
  clearTimeout(titleSaveTimer);
  titleSaveTimer = null;
  const work = activeWork;
  const parent = document.querySelector('[name="parent-page"]:checked');
  if (!work || published || !parent || !el('compose-space').value) return Promise.resolve(false);
  if (!bodyHasContent) {
    el('work-status').textContent = '본문을 입력하면 변경 사항이 저장됩니다.';
    return Promise.resolve(false);
  }
  if (draftStorage.length > 100000) {
    el('work-status').textContent = '본문은 100,000자까지 저장할 수 있습니다.';
    return Promise.resolve(false);
  }
  const snapshot = {
    title: el('draft-title').value, storage: draftStorage, images: [...draftImages.values()],
    chat: [...chatHistory], space_key: el('compose-space').value,
    space_name: el('selected-space-name').textContent, parent_id: parent.value,
    parent_title: parent.labels[0]?.textContent.trim() || parent.value,
  };
  const save = async () => {
    try {
      const result = await draftPost('/history/save', { page_id: work.id, version: work.version, snapshot });
      work.version = result.version;
      if (activeWork === work) el('work-status').textContent = '';
      return true;
    } catch (error) {
      if (activeWork === work) el('work-status').textContent = '초안 저장 실패 · ' + error.message;
      return false;
    }
  };
  work.saving = work.saving.then(save);
  return work.saving;
}
function scheduleWorkSave() {
  clearTimeout(titleSaveTimer);
  titleSaveTimer = setTimeout(saveWork, 500);
}
el('draft-title').addEventListener('input', () => {
  updatePublish();
  scheduleWorkSave();
});
el('view-content').addEventListener('focusout', () => { if (titleSaveTimer) saveWork(); });
el('draft-title').addEventListener('change', () => { if (titleSaveTimer) saveWork(); });
el('page-tree').addEventListener('change', () => { if (activeWork) saveWork(); });

function displayReceipt(receipt) {
  published = true;
  el('publish-title').textContent = receipt.title;
  el('publish-space').textContent = receipt.space_name;
  el('publish-parent').textContent = receipt.parent_title;
  el('publish-time').textContent = workDate.format(new Date(receipt.published_at));
  el('publish-images').textContent = receipt.image_count + '개';
  el('published-link').href = receipt.url;
  el('publish-status').textContent = receipt.warning || '';
  showStep(3);
  updatePublish();
}
el('publish-progress').addEventListener('cancel', event => event.preventDefault());
el('publish-draft').addEventListener('click', async () => {
  if (el('publish-draft').disabled || !activeWork) return;
  const request = new AbortController();
  publishing = request;
  el('publish-stage').textContent = '현재 초안을 저장하고 있습니다.';
  el('publish-progress').showModal();
  updatePublish();
  try {
    if (!await saveWork()) {
      if (activeWork?.version) {
        el('publish-stage').textContent = '기존 발행 기록을 확인하고 있습니다.';
        const recorded = await draftPost('/history/get', { page_id: activeWork.id }, request.signal);
        if (recorded.receipt && publishing === request) displayReceipt(recorded.receipt);
      }
      return;
    }
    if (publishing !== request) return;
    el('publish-stage').textContent = '제목 중복 여부를 확인한 뒤 Confluence에 발행합니다.';
    const receipt = await draftPost('/history/publish', { page_id: activeWork.id, version: activeWork.version }, request.signal);
    if (publishing !== request) return;
    displayReceipt(receipt);
  } catch (error) {
    if (publishing !== request) return;
    if (error.code === 'duplicate_title') {
      titleConflict = { space: el('compose-space').value, title: el('draft-title').value.trim(), message: error.message };
      el('work-status').textContent = '';
    } else {
      el('work-status').textContent = error.message;
    }
  } finally {
    if (publishing === request) {
      el('publish-progress').close();
      publishing = null;
      updatePublish();
      if (published) el('publish-heading').focus();
      if (el('title-warning').textContent) el('draft-title').focus();
    }
  }
});

async function openWork(id, kind = 'create') {
  if (publishing || generation || revision) return;
  const load = ++historyLoad;
  try {
    const row = await draftPost('/history/get', { page_id: id, kind });
    if (load !== historyLoad || location.hash !== '#history') return;
    if (kind === 'edit') { await pageEditor.resume(row); return; }
    resetDraft();
    clearSources();
    renderSpacePicker();
    activeWork = { id, version: row.version, saving: Promise.resolve() };
    location.hash = 'compose';
    if (row.receipt) { displayReceipt(row.receipt); return; }
    const data = row.snapshot;
    el('compose-space').value = data.space_key;
    showSelectedSpaceName();
    const parent = pageNode({id:data.parent_id, title:data.parent_title, has_children:false}, data.space_key);
    el('page-tree').replaceChildren(parent);
    parent.querySelector('input').checked = true;
    el('tree-panel').hidden = false;
    el('draft-title').value = data.title;
    draftStorage = data.storage;
    draftImages = new Map(data.images.map(image => [image.name,image]));
    chatHistory = data.chat;
    for (const turn of chatHistory) { chatBubble(turn.message,true); chatBubble(turn.reply); }
    showStep(2);
    updatePublish();
    await previewDraft();
  } catch (error) { el('history-status').textContent = error.message; }
}

const historyRemoveDialog = el('history-remove-dialog');
let removeTarget;
function confirmRemoval(row) {
  removeTarget = row;
  const title = row.title || '제목 없는 초안';
  el('history-remove-message').textContent = row.published
    ? '「' + title + '」의 작업 기록을 제거할까요? 발행한 Confluence 페이지는 유지됩니다.'
    : '「' + title + '」의 작업 기록과 수정 대화를 제거할까요?';
  el('history-remove-error').textContent = '';
  historyRemoveDialog.showModal();
}
el('history-remove-cancel').addEventListener('click', () => historyRemoveDialog.close());
historyRemoveDialog.addEventListener('cancel', event => { if (el('history-remove-confirm').disabled) event.preventDefault(); });
el('history-remove-confirm').addEventListener('click', async () => {
  const {page_id: id, kind} = removeTarget;
  const button = el('history-remove-confirm');
  if (button.disabled) return;
  button.disabled = el('history-remove-cancel').disabled = true;
  try {
    await draftPost('/history/remove', { page_id: id, kind });
    if (kind === 'edit') pageEditor.forget(id);
    if (kind !== 'edit' && activeWork?.id === id) { resetDraft(); clearSources(); renderSpacePicker(); }
    historyRemoveDialog.close();
    await loadWorkHistory();
  } catch (error) {
    el('history-remove-error').textContent = error.message;
  } finally {
    button.disabled = el('history-remove-cancel').disabled = false;
  }
});
function historyAction(label, path, action) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'history-action';
  button.title = label;
  button.setAttribute('aria-label', label);
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  const icon = document.createElementNS(svg.namespaceURI, 'path');
  icon.setAttribute('d', path);
  svg.append(icon);
  button.append(svg);
  button.addEventListener('click', action);
  return button;
}

async function loadWorkHistory() {
  const load = ++historyLoad;
  const status = el('history-status');
  status.textContent = '작업 기록을 불러오는 중입니다.';
  const drafts = el('history-drafts'), completed = el('history-published');
  el('drafts-count').textContent = '';
  el('published-count').textContent = '';
  drafts.replaceChildren();
  completed.replaceChildren();
  try {
    if (titleSaveTimer) await saveWork();
    await activeWork?.saving;
    await pageEditor.flush();
    const rows = await draftPost('/history/list', {});
    if (load !== historyLoad || location.hash !== '#history') return;
    for (const row of rows) {
      const li = document.createElement('li');
      const title = document.createElement('strong');
      title.textContent = row.title || '제목 없는 초안';
      const meta = document.createElement('small');
      meta.textContent = [row.kind === 'edit' ? '페이지 편집' : '페이지 작성', row.space_name, (row.published ? '완료 ' : '수정 ') + workDate.format(new Date(row.updated_at))].filter(Boolean).join(' · ');
      const edit = row.kind === 'edit';
      const open = historyAction(row.published ? (edit ? '편집한 페이지 열기' : '발행 명세 보기') : '이어서 작업',
        row.published ? 'M5 3h10l4 4v14H5z M14 3v5h5 M8 12h8 M8 16h6'
          : 'm15 5 4 4 M4 20l4-1L20 7a2.8 2.8 0 0 0-4-4L4 15z', () => {
            if (edit && row.published) window.open(row.url, '_blank', 'noopener,noreferrer');
            else openWork(row.page_id, row.kind);
          });
      const remove = historyAction('작업 기록 제거', 'M3 6h18 M9 6V3h6v3 M6 6l1 15h10l1-15 M10 10v7m4-7v7',
        () => confirmRemoval(row));
      remove.classList.add('history-remove');
      remove.disabled = row.page_id === activeWork?.id && !!(generation || publishing || revision);
      const copy = document.createElement('span');
      copy.append(title, meta);
      open.classList.add('history-open');
      open.setAttribute('aria-label', open.title + ' · ' + title.textContent);
      remove.setAttribute('aria-label', remove.title + ' · ' + title.textContent);
      open.append(copy);
      li.append(open, remove);
      (row.published ? completed : drafts).append(li);
    }
    for (const [list, count, message] of [
      [drafts, el('drafts-count'), '미완료 작업이 없습니다.'],
      [completed, el('published-count'), '완료한 작업이 없습니다.'],
    ]) {
      count.textContent = list.childElementCount + '건';
      if (!list.childElementCount) {
        const empty = document.createElement('li');
        empty.className = 'history-empty';
        empty.textContent = message;
        list.append(empty);
      }
    }
    status.textContent = '';
  } catch (error) { if (load === historyLoad) status.textContent = error.message; }
}

const templateLibrary = setupTemplates(el, syncWritingMode, goToLogin);

const pageEditor = setupPageEdit(el, studioPost);

const admin = setupAdmin(el, studioPost);
