import { test, expect } from '@playwright/test';

// The regular (unconfigured) build must not attempt SSO or replace AX login.
test('unconfigured callback is safe and refreshable', async ({ page }) => {
  const errors = [];
  const ssoRequests = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => { if (request.url().includes('gsso.wia.co.kr')) ssoRequests.push(request.url()); });
  await page.goto('/nssoagent/login');
  await expect(page.getByText('이 환경에는 SSO 테스트 설정이 적용되지 않았습니다.')).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'GSSO 연동 확인' })).toBeVisible();
  expect(errors).toEqual([]);
  expect(ssoRequests).toEqual([]);
  const response = await page.request.get('/api/auth/me');
  expect(response.status()).toBe(401);
});
