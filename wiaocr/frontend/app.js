const byId = id => document.getElementById(id);
const fileInput = byId('file'), prompt = byId('prompt'), drop = byId('drop');
const status = byId('status'), output = byId('output'), run = byId('run');
const presets = document.querySelectorAll('[data-prompt]');
let selected = null, busy = false;

function update() {
  run.disabled = busy || !selected || !prompt.value.trim();
  run.textContent = busy ? '인식 중…' : '인식 시작';
  for (const button of presets) {
    button.disabled = busy;
    button.setAttribute('aria-pressed', String(button.dataset.prompt === prompt.value.trim()));
  }
  fileInput.disabled = prompt.disabled = busy;
}
function choose(files) {
  if (busy) return;
  selected = files.length === 1 && files[0].size > 0 && files[0].size <= 20 * 1024 * 1024 ? files[0] : null;
  byId('filename').textContent = selected?.name || '클릭하거나 파일을 끌어오세요';
  status.textContent = selected ? '' : '20 MB 이하의 파일 한 개를 선택하세요.';
  update();
}
fileInput.addEventListener('change', () => choose(fileInput.files));
drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); choose(e.dataTransfer.files); });
for (const button of presets) button.onclick = () => { prompt.value = button.dataset.prompt; update(); };
prompt.oninput = update;
function resultElement(text, task) {
  if (task === 'Table Recognition:') {
    const lines = text.trim().replace(/<nl>$/, '').split('<nl>');
    if (lines.every(line => /^(?:(?:<fcel>|<ecel>)[^<>]*)+$/.test(line.trim()))) {
      const table = document.createElement('table');
      for (const line of lines) {
        const row = table.insertRow();
        for (const value of line.trim().split(/<(?:fcel|ecel)>/).slice(1)) row.insertCell().textContent = value;
      }
      return table;
    }
  }
  const content = document.createElement('pre');
  content.textContent = text || '인식된 내용이 없습니다.';
  return content;
}
document.querySelector('form').onsubmit = async e => {
  e.preventDefault();
  if (run.disabled) return;
  busy = true; update();
  status.textContent = '문서를 읽고 있습니다.'; output.replaceChildren();
  try {
    const res = await fetch('./api/recognize', {method:'POST', headers:{'X-OCR-Prompt':encodeURIComponent(prompt.value.trim())}, body:selected});
    if (!(res.headers.get('content-type') || '').includes('application/json')) throw new Error('서버 응답을 확인할 수 없습니다.');
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || '문서를 읽지 못했습니다.');
    data.pages.forEach((text, i) => {
      const heading = document.createElement('h3');
      heading.textContent = (i + 1) + '페이지';
      output.append(heading, resultElement(text, prompt.value.trim()));
    });
    status.textContent = data.pages.length + '페이지 인식 완료';
  } catch (error) { status.textContent = error.message; }
  finally { busy = false; update(); }
};
update();
