// Only text blocks identified during Confluence conversion are editable. All other
// nodes stay in the original XML document, including macro parameters and attachments.
const inline = new Set(['strong', 'b', 'em', 'i', 'sub', 'sup', 'code', 'br']);
const containers = new Set(['li', 'td', 'th', 'blockquote']);
const serializer = new XMLSerializer();

function copyInline(node, doc) {
  if (node.nodeType === Node.TEXT_NODE) return doc.createTextNode(node.data);
  const tag = node.localName;
  const result = inline.has(tag) ? doc.createElement(tag) : doc.createDocumentFragment();
  for (const child of node.childNodes) result.append(copyInline(child, doc));
  return result;
}

function readParagraphs(editor, xml) {
  const paragraphs = [];
  let current = xml.createDocumentFragment();
  function finish() {
    // Browsers use a final br as a caret placeholder at the end of an editable line.
    if (current.lastChild?.localName === 'br') current.lastChild.remove();
    if (!current.hasChildNodes()) current.append(xml.createElement('br'));
    paragraphs.push(current);
    current = xml.createDocumentFragment();
  }
  for (const child of editor.childNodes) {
    if (child.localName === 'div' || child.localName === 'p') {
      if (current.hasChildNodes()) finish();
      for (const part of child.childNodes) current.append(copyInline(part, xml));
      finish();
    } else {
      current.append(copyInline(child, xml));
    }
  }
  if (current.hasChildNodes() || !paragraphs.length) finish();
  return paragraphs;
}

export function enableDraftEditing(view, storage, onEdit) {
  const xml = new DOMParser().parseFromString(
    '<root xmlns:ac="http://atlassian.com/content" xmlns:ri="http://atlassian.com/resource/identifier">' + storage + '</root>',
    'application/xml');
  const root = xml.documentElement;
  if (root.localName !== 'root') return;
  const sources = Array.from(root.getElementsByTagName('*'));
  const claimed = new Set();
  for (const host of view.querySelectorAll('[data-studio-block]')) {
    const source = sources[Number(host.dataset.studioBlock)];
    if (!source || claimed.has(source) || source.localName !== host.localName) continue;
    claimed.add(source);
    const editor = document.createElement('div');
    editor.contentEditable = 'true';
    editor.setAttribute('role', 'textbox');
    editor.setAttribute('aria-label', '초안 본문 편집');
    editor.setAttribute('aria-multiline', 'true');
    const line = document.createElement('div');
    for (const child of source.childNodes) line.append(copyInline(child, document));
    const blank = !source.textContent.trim() && Array.from(source.children).every(child => child.localName === 'br');
    host.classList.toggle('draft-blank', source.localName === 'p' && blank);
    if (!line.hasChildNodes() || (!blank && line.lastChild.localName === 'br')) line.append(document.createElement('br'));
    editor.append(line);
    host.replaceChildren(editor);
    let blocks = [source];
    editor.addEventListener('input', () => {
      const paragraphs = readParagraphs(editor, xml);
      host.classList.toggle('draft-blank', source.localName === 'p' && !editor.textContent.trim());
      if (containers.has(source.localName)) {
        if (paragraphs.length === 1) source.replaceChildren(paragraphs[0]);
        else source.replaceChildren(...paragraphs.map(content => {
          const p = xml.createElement('p');
          p.append(content);
          return p;
        }));
      } else {
        const next = paragraphs.map((content, i) => {
          const block = i ? xml.createElement('p') : source.cloneNode(false);
          block.append(content);
          return block;
        });
        blocks[0].before(...next);
        for (const block of blocks) block.remove();
        blocks = next;
      }
      const wrapped = serializer.serializeToString(root);
      const hasContent = root.textContent.trim() !== '' ||
        root.getElementsByTagNameNS('http://atlassian.com/content', 'image').length > 0;
      onEdit(wrapped.slice(wrapped.indexOf('>') + 1, -'</root>'.length), hasContent);
    });
    editor.addEventListener('paste', event => {
      event.preventDefault();
      document.execCommand('insertText', false, event.clipboardData.getData('text/plain'));
    });
    editor.addEventListener('drop', event => event.preventDefault());
  }
}
