// Offline-only HAR inspection: never replay requests or return credentials.
const hosts = new Set(['autoway.hyundai.net', 'autowaymail.hyundai.net', 'approval.hmg-corp.io']);
const empty = () => ({ mail: [], calendar: [], approval: [], board: [] });
const str = v => ['string', 'number'].includes(typeof v) ? String(v).trim().slice(0, 60000) : '';
const doc = (raw, type = 'text/html') => { if (type !== 'text/html') return new DOMParser().parseFromString(raw, type); const template = document.createElement('template'); template.innerHTML = raw; return template.content; };
const field = (node, selector) => node?.querySelector(selector)?.textContent?.trim() || '';
const plain = raw => { const d = doc(raw); d.querySelectorAll('script,style,iframe,object,embed').forEach(n => n.remove()); return (d.textContent || '').trim().slice(0, 60000); };
const pick = (o, keys) => keys.map(k => str(o?.[k])).find(Boolean) || '';
function body(c) { return c?.encoding === 'base64' ? new TextDecoder().decode(Uint8Array.from(atob(c.text), c => c.charCodeAt(0))) : c?.text || ''; }
function json(raw) { let v = JSON.parse(raw); if (v && typeof v === 'object' && 'd' in v) v = v.d; if (typeof v === 'string' && /^\s*[\[{]/.test(v)) v = JSON.parse(v); return v; }
function label(d, name) { for (const n of d.querySelectorAll('th,.c-table__th')) if (n.textContent.includes(name)) return n.nextElementSibling?.textContent?.trim() || ''; return ''; }
export function parseAutowayHar(har, filename) {
  if (!Array.isArray(har?.log?.entries)) throw new Error('HAR 형식이 아닙니다.');
  const data = empty(), captured = new Set(); let skipped = 0;
  for (const e of har.log.entries) {
    try {
      const u = new URL(e.request?.url), p = u.pathname;
      if (!hosts.has(u.hostname) || e.response?.status !== 200) continue;
      const raw = body(e.response.content), date = new Date(e.startedDateTime);
      const meta = { source: filename, capturedAt: Number.isNaN(date.valueOf()) ? '' : date.toISOString() };
      const add = (key, row) => { captured.add(key); data[key].push({ ...meta, body: '', date: '', subtitle: '', detail: false, ...row }); };
      if (u.hostname === 'autowaymail.hyundai.net' && p.endsWith('/Mail/List.aspx')) {
        const d = doc(raw), rows = [...d.querySelectorAll('.m-list__item')];
        if (rows.length) captured.add('mail');
        for (const row of rows) {
          const title = field(row, '.m-list__subject-link') || field(row, '.m-list__subject');
          if (title) add('mail', { title, subtitle: field(row, '.m-list__sender-link-name'), date: field(row, '.m-list__date'), kind: '목록' });
        }
      } else if (u.hostname === 'autowaymail.hyundai.net' && p.endsWith('/GetMailItem')) {
        const payload = json(raw); if (typeof payload !== 'string') continue;
        const item = doc(payload, 'text/xml').querySelector('MailItem'); if (!item) continue;
        add('mail', { title: field(item, 'Subject') || '(제목 없음)', subtitle: field(item, 'FromSender Name'), date: field(item, 'DateReceive'), body: plain(field(item, 'Body')), kind: '상세 기록', detail: true });
      } else if (u.hostname === 'autoway.hyundai.net' && p.endsWith('/GetScheduler')) {
        const rows = json(raw); if (!Array.isArray(rows)) continue; captured.add('calendar');
        for (const r of rows) add('calendar', { title: str(r.title) || '(제목 없음)', subtitle: str(r.Location), date: str(r.start), end: str(r.end), kind: String(r.IsAllDayEvent).toLowerCase() === 'true' ? '종일' : '일정', detail: true });
      } else if (u.hostname === 'approval.hmg-corp.io' && p.endsWith('/personal/get')) {
        const rows = json(raw)?.data?.content; if (!Array.isArray(rows)) continue; captured.add('approval');
        for (const r of rows) add('approval', { title: pick(r, ['documentTitle', 'title', 'subject', 'documentName']) || '(제목 필드 확인 필요)', subtitle: pick(r, ['drafterName', 'writerName', 'authorName']), date: pick(r, ['draftDate', 'createdDate', 'createdAt']), kind: '결재 목록' });
      } else if (u.hostname === 'autoway.hyundai.net' && p.includes('/board/') && p.endsWith('/inplview.aspx')) {
        for (const a of doc(raw).querySelectorAll('tr[iid] a[href*="listform.aspx"]')) if (a.textContent.trim()) add('board', { title: a.textContent.trim(), subtitle: '업무게시판', kind: '목록' });
      } else if (u.hostname === 'autoway.hyundai.net' && p.includes('/board/') && p.endsWith('/DispForm.aspx')) {
        const d = doc(raw), article = d.querySelector('.p-detail-board__content'); if (!article) continue;
        add('board', { title: (field(d, '#Title td') || field(d, '#Title')).replace(/^제목\s*/, '') || '(제목 확인 필요)', subtitle: label(d, '작성자') || '업무게시판', date: label(d, '작성일'), body: plain(article.innerHTML), kind: '상세 기록', detail: true });
      }
    } catch { skipped++; }
  }
  return { data, captured: [...captured], skipped };
}
export function mergeCaptures(results) {
  const data = empty(), captured = new Set();
  for (const r of results) { r.captured.forEach(k => captured.add(k)); for (const k of Object.keys(data)) data[k].push(...r.data[k]); }
  for (const k of Object.keys(data)) {
    const unique = new Map();
    for (const r of data[k]) { const id = JSON.stringify([r.title, r.subtitle, r.date, r.end, r.body, r.detail]); if (!unique.has(id) || r.capturedAt > unique.get(id).capturedAt) unique.set(id, r); }
    data[k] = [...unique.values()];
  }
  return { data, captured: [...captured] };
}
