import { test, expect } from '@playwright/test';
function entry(host, path, content, mime = 'application/json') {
  return { startedDateTime: '2026-12-29T01:00:00Z', request: { url: `https://${host}${path}`, headers: [{ name: 'Cookie', value: 'SECRET_TEST_COOKIE' }] }, response: { status: 200, content: { text: content, mimeType: mime } } };
}
const sample = { log: { entries: [
  entry('autowaymail.hyundai.net', '/WebMail/Mail/List.aspx', '<div class="m-list__item"><a class="m-list__subject-link">검증 메일</a><span class="m-list__sender-link-name">예시 발신자</span><span class="m-list__date">12.29</span></div><img src="https://example.invalid/tracker">', 'text/html'),
  entry('autowaymail.hyundai.net', '/WebMail/Controls/MailWebService.asmx/GetMailItem', JSON.stringify({ d: '<Return><MailItem><Subject>상세 검증</Subject><Body>&lt;p&gt;안전한 본문&lt;/p&gt;&lt;script&gt;window.HAR_EXECUTED=true&lt;/script&gt;&lt;img src="https://example.invalid/body-tracker"&gt;</Body><FromSender><Name>예시 발신자</Name></FromSender></MailItem></Return>' })),
  entry('autoway.hyundai.net', '/Main/Scheduler/SchdulerRead.aspx/GetScheduler', JSON.stringify({ d: JSON.stringify([{ title: '검증 일정', start: '2026-12-29T10:00:00', end: '2026-12-29T11:00:00', Location: '예시 회의실' }]) })),
  entry('approval.hmg-corp.io', '/box/online/api/v1/personal/get', JSON.stringify({ data: { content: [] } })),
  entry('autoway.hyundai.net', '/board/H103/Lists/example/DispForm.aspx', '<table><tr id="Title"><th>제목</th><td>검증 게시글</td></tr></table><div class="p-detail-board__content">게시글 본문</div>', 'text/html'),
] } };
test('imports captured data locally, shows details, never replays credentials, clears on reload', async ({ page }) => {
  await page.goto('/sso-check');
  await page.getByRole('button', { name: 'HAR 조회 화면 검증' }).click();
  const outbound = []; page.on('request', r => outbound.push(r.url()));
  await page.getByLabel('HAR 파일 선택').setInputFiles({ name: 'synthetic.har', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(sample)) });
  await expect(page.getByRole('status')).toContainText('1개 파일');
  await expect(page.getByText('검증 메일', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: /상세 검증/ }).click();
  await expect(page.locator('dialog')).toContainText('안전한 본문');
  await expect(page.locator('dialog')).not.toContainText('HAR_EXECUTED');
  await page.getByRole('button', { name: '상세 닫기' }).click();
  await page.getByRole('tab', { name: /나의 일정/ }).click();
  await expect(page.getByText('검증 일정', { exact: true })).toBeVisible();
  await page.getByLabel('기록 검색').fill('없는 제목');
  await expect(page.getByText('검색 결과가 없습니다.')).toBeVisible();
  await page.getByRole('tab', { name: /결재 목록/ }).click();
  await expect(page.getByText('캡처된 응답에 항목이 없습니다.')).toBeVisible();
  await page.getByRole('tab', { name: /업무게시판/ }).click();
  await page.getByRole('button', { name: /검증 게시글/ }).click();
  await expect(page.locator('dialog')).toContainText('게시글 본문');
  await page.keyboard.press('Escape');
  expect(await page.evaluate(() => window.HAR_EXECUTED)).toBeUndefined();
  expect(outbound).toEqual([]);
  await expect(page.locator('body')).not.toContainText('SECRET_TEST_COOKIE');
  await page.reload();
  await page.getByRole('button', { name: 'HAR 조회 화면 검증' }).click();
  await expect(page.getByText('나의 메일 기록을 불러오세요.')).toBeVisible();
});
test('rejects invalid files and keeps empty state', async ({ page }) => {
  await page.goto('/sso-check');
  await page.getByRole('button', { name: 'HAR 조회 화면 검증' }).click();
  await page.getByLabel('HAR 파일 선택').setInputFiles({ name: 'bad.har', mimeType: 'application/json', buffer: Buffer.from('{}') });
  await expect(page.getByRole('status')).toContainText('0개 파일');
  await expect(page.getByText('나의 메일 기록을 불러오세요.')).toBeVisible();
});
