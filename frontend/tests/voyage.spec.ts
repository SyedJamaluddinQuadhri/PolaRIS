import {expect, test} from '@playwright/test';

test('plays a recorded acquisition, observes its delivery and matches the backend result', async ({page, request}) => {
  const {voyage} = await (await request.get('/validation/integrated/22/S5')).json();
  await page.goto('/');
  await page.getByRole('button', {name: 'Voyage replay'}).click();
  await page.getByLabel('Demo scenario').selectOption('22');
  const seek = page.getByRole('slider', {name: 'Voyage step'});
  await expect(seek).toHaveAttribute('max', String(voyage.events.length));
  await page.getByRole('button', {name: 'Start voyage'}).click();
  await page.getByRole('button', {name: 'Pause voyage'}).click();
  await seek.fill(String(voyage.events.findIndex((e: {hour: number}) => e.hour === voyage.observation.opportunity_hour)));
  await expect(page.getByLabel('Decision inspector')).toContainText('awaiting observation');
  await expect(page.getByText('observation applied')).toHaveCount(0);
  await page.getByRole('button', {name: 'Inspect observation estimates'}).click();
  await expect(page.getByRole('columnheader', {name: 'Net value'})).toBeVisible();
  await page.getByRole('button', {name: 'Advance one step'}).click();
  await expect(page.getByText('observation applied')).toBeVisible();
  await expect(page.getByRole('button', {name: /route switched/})).toBeVisible();
  await seek.fill(String(voyage.events.length));
  await expect(page.getByLabel('Decision inspector')).toContainText('Destination reached');
  await expect(page.getByLabel('Decision inspector')).toContainText(
    voyage.total.toLocaleString('en', {maximumFractionDigits: 3}));
  await page.getByRole('button', {name: 'Reset voyage'}).click();
  await expect(seek).toHaveValue('0');
});

test('distinguishes a complete route from an incomplete voyage on a mobile viewport', async ({page}) => {
  await page.setViewportSize({width: 375, height: 812});
  await page.goto('/');
  await page.getByRole('button', {name: 'Voyage replay'}).click();
  await page.getByLabel('Demo scenario').selectOption('36');
  const seek = page.getByRole('slider', {name: 'Voyage step'});
  await expect(seek).toBeVisible();
  await seek.fill((await seek.getAttribute('max'))!);
  await expect(page.getByText('Voyage ended without arrival')).toBeVisible();
  await page.getByLabel('Navigation policy').selectOption('S0');
  await expect(seek).toHaveValue('0');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
});

test('shows an actionable error for unavailable replay data', async ({page}) => {
  await page.route('**/validation/integrated/**', (route) => route.fulfill({
    status: 503, json: {detail: 'Verified integrated voyage replay is unavailable.'},
  }));
  await page.goto('/');
  await page.getByRole('button', {name: 'Voyage replay'}).click();
  await expect(page.getByRole('alert')).toContainText('Verified integrated voyage replay is unavailable.');
  await page.unroute('**/validation/integrated/**');
  await page.getByRole('button', {name: 'Retry voyage'}).click();
  await expect(page.getByRole('heading', {name: 'Vessel progression'})).toBeVisible();
});

test('scores actual planner observations and exposes the keyboard map inspector', async ({page}) => {
  await page.goto('/');
  await page.getByRole('button', {name: 'Evaluate observations'}).click();
  const panel = page.getByRole('region', {name: 'Observation evaluation'});
  await expect(panel.getByRole('columnheader', {name: 'Gross value'})).toBeVisible();
  await page.getByLabel('Map layer').selectOption('spread');
  const map = page.getByLabel('Polar-stereographic forecast grid with selected navigation routes');
  await expect(page.getByText('Loading forecast layers…')).toHaveCount(0);
  await map.press('Enter');
  await expect(page.getByText(/member SD/)).toBeVisible();
  await page.getByRole('button', {name: 'Pan map left'}).click();
  await page.getByRole('button', {name: 'Reset map zoom'}).click();
});

test('judge rehearsal fits four viewport sizes and exports the selected route', async ({page}, info) => {
  for (const [width,height] of [[1440,900],[1280,720],[768,1024],[375,812]]) {
    await page.setViewportSize({width,height});
    await page.goto('/');
    await expect(page.getByRole('button',{name:'Export selected route'})).toBeVisible();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  const downloading = page.waitForEvent('download');
  await page.getByRole('button',{name:'Export selected route'}).click();
  const download = await downloading;
  expect(download.suggestedFilename()).toMatch(/^polaris-.*\.json$/);
  await download.saveAs(info.outputPath('route.json'));
  await page.getByRole('button',{name:'Voyage replay'}).click();
  await page.getByLabel('Demo scenario').selectOption('22');
  await page.getByRole('button',{name:'Advance one step'}).click();
  await page.reload();
  await expect(page.getByRole('heading',{name:'Navigation command center'})).toBeVisible();
});
