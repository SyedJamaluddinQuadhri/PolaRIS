import { expect, test } from '@playwright/test';

test('offline replay, map layers, update and scientific reports', async ({ page, baseURL }) => {
  const failures: string[] = [];
  const external: string[] = [];
  page.on('pageerror', (error) => failures.push(error.message));
  await page.route('**/*', (route) => {
    if (!route.request().url().startsWith(baseURL!)) {
      external.push(route.request().url());
      return route.abort();
    }
    return route.continue();
  });
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Navigation command center'})).toBeVisible();
  await expect(page.getByLabel('Polar-stereographic forecast grid with selected navigation routes')).toBeVisible();
  await expect(page.getByRole('row').filter({hasText: 'Balanced'})).toContainText('km');
  await expect(page.getByRole('row')).toHaveCount(5);
  await page.getByLabel('Map layer').selectOption('hazard');
  await expect(page.getByText('Threshold frequency', {exact: false})).toBeVisible();
  await page.getByLabel('Forecast timeline').fill('24');
  await expect(page.getByText('+24 h', {exact: true}).first()).toBeVisible();
  await page.getByLabel('Vessel profile').selectOption('ice-capable');
  await expect(page.getByRole('row').filter({hasText: 'Balanced'})).toContainText('km');
  await page.getByLabel('Vessel profile').selectOption('research');
  await page.getByLabel('Scenarios').selectOption('independent');
  await expect(page.getByRole('row').filter({hasText: 'Balanced'})).toContainText('km');
  await page.getByLabel('Scenarios').selectOption('coupled');
  await page.getByLabel('Replay event').selectOption('withheld');
  const replan = page.waitForResponse((response) => response.url().endsWith('/route/replan'));
  await page.getByRole('button', {name: 'Apply simulated update'}).click();
  expect((await replan).ok()).toBeTruthy();
  await expect(page.getByText('ROUTE SWITCHED')).toBeVisible();
  await expect(page.getByText('Hold evidence fixed', {exact: true})).toBeVisible();
  await page.getByRole('button', {name: 'Reset replay'}).click();
  await expect(page.getByRole('button', {name: 'Apply simulated update'})).toBeVisible();
  await page.getByRole('button', {name: 'Research'}).click();
  await expect(page.getByRole('heading', {name: 'Historical forecast baselines'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Controlled route ablations'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Iceberg drift hindcast'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Issue-time sea-ice benchmark'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Historical sea-ice route replay'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Route sensitivity and exact benchmark'})).toBeVisible();
  expect(failures).toEqual([]);
  expect(external).toEqual([]);
});

test('mobile controls and route table fit the viewport', async ({ page }) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/');
  await expect(page.getByRole('button', {name: 'Apply simulated update'})).toBeVisible();
  const fits = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
  expect(fits).toBe(true);
});

test('observation correction keeps the selected absolute UTC departure', async ({page}) => {
  const initial = page.waitForResponse((response) => response.url().endsWith('/route/optimize') && response.ok());
  await page.goto('/');
  const response = await initial;
  const departure = response.request().postDataJSON().departure_time;
  const selected = page.getByLabel('Departure (UTC)', {exact: true});
  await expect(selected).toHaveValue(departure);
  const replan = page.waitForResponse((response) => response.url().endsWith('/route/replan'));
  await page.getByRole('button', {name: 'Apply simulated update'}).click();
  expect((await replan).ok()).toBeTruthy();
  await expect(page.getByText('This simulated observation corrects a 100 km track initialization error.')).toBeVisible();
  await expect(selected).toHaveValue(departure);
});

test('API documentation loads entirely offline', async ({ page, baseURL }) => {
  const external: string[] = [];
  await page.route('**/*', (route) => {
    if (new URL(route.request().url()).origin !== new URL(baseURL!).origin) {
      external.push(route.request().url());
      return route.abort();
    }
    return route.continue();
  });
  await page.goto('/docs');
  await expect(page.getByText('/forecast/iceberg', {exact:true})).toBeVisible();
  expect(external).toEqual([]);
});

test('project bundle link is visible on mobile when enabled', async ({ page }) => {
  await page.setViewportSize({width:390, height:844});
  await page.route('**/health', (route) => route.fulfill({
    json: {status:'ok', source_bundle:true},
  }));
  await page.goto('/');
  await expect(page.getByRole('link', {name:'Download source bundle'})).toHaveAttribute('href','/source-bundle');
  await expect(page.getByRole('link', {name:'Download source bundle'})).toBeVisible();
});
