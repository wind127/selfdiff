import type {Page} from 'playwright/test';

export async function openWorkspace(page: Page) {
  const bootstrap = process.env.SELFDIFF_TEST_BOOTSTRAP;
  if (!bootstrap) throw new Error('Run the workspace tests via the Playwright config');
  const fragment = new URLSearchParams();
  fragment.set('token', bootstrap);
  await page.goto('/#' + fragment.toString());
}
