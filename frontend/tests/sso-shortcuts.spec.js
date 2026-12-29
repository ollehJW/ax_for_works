import { test, expect } from '@playwright/test';
test('provides four isolated new-tab shortcuts without upload or data lookup', async ({ page }) => {
  await page.goto('/sso-check');
  await page.getByRole('button', { name: '바로가기 화면 미리보기' }).click();
  for (const [name, url] of [
    ['메일 열기 (새 탭)', 'https://autowaymail.hyundai.net/'],
    ['결재 열기 (새 탭)', 'https://approval.hmg-corp.io/'],
    ['일정 열기 (새 탭)', 'https://autoway.hyundai.net/Main/Scheduler/Myschduler.aspx'],
    ['업무게시판 열기 (새 탭)', 'https://autoway.hyundai.net/board/H103/Lists/H10300008/AllItems.aspx'],
  ]) {
    const link = page.getByRole('link', { name, exact: true });
    await expect(link).toHaveAttribute('href', url);
    await expect(link).toHaveAttribute('target', '_blank');
    await expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  }
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expect(page.locator('input[type=file]')).toHaveCount(0);
  await expect(page.getByText('GSSO 인증 완료', { exact: true })).toHaveCount(0);
});
