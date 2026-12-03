import { expect, test as base } from '@playwright/test';
import type { Environment, Route, RouteMode, Trace } from '../src/types';

const test = base.extend<{ offlineGuard: void }>({
  offlineGuard: [async ({ context, page, baseURL }, use) => {
    const failures: string[] = [];
    const external: string[] = [];
    const origin = new URL(baseURL!).origin;
    page.on('pageerror', (error) => failures.push(error.message));
    await context.route('**/*', (route) => {
      const url = route.request().url();
      if (new URL(url).origin !== origin) {
        external.push(url);
        return route.abort();
      }
      return route.continue();
    });
    await use();
    expect(failures).toEqual([]);
    expect(external).toEqual([]);
  }, { auto: true }],
});

test('offline replay, map layers, update and scientific reports', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Navigation command center'})).toBeVisible();
  await expect(page.getByLabel('Polar-stereographic forecast grid with selected navigation routes')).toBeVisible();
  await expect(page.getByRole('row').filter({hasText: 'Balanced'})).toContainText('km');
  await expect(page.getByRole('row')).toHaveCount(5);
  await page.getByLabel('Map layer').selectOption('hazard');
  await expect(page.getByText('Threshold frequency', {exact: false})).toBeVisible();
  await page.getByLabel('Forecast timeline').fill('24');
  await expect(page.getByText('+24 h', {exact: true}).first()).toBeVisible();
  await page.getByLabel('Map layer').selectOption('age');
  await expect(page.locator('.map-tag')).toContainText('Observation age');
  await page.getByLabel('Map layer').selectOption('quality');
  await expect(page.locator('.map-tag')).toContainText('Evidence class');
  await page.getByRole('checkbox', {name: 'Iceberg ensembles'}).uncheck();
  await expect(page.getByRole('checkbox', {name: 'Iceberg ensembles'})).not.toBeChecked();
  await page.getByRole('checkbox', {name: 'Iceberg ensembles'}).check();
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
  await expect(page.getByText('ARCHIVAL OBSERVATION DATES', {exact: true})).toBeVisible();
  await expect(page.getByText('PRESCRIBED FORCING', {exact: true})).toBeVisible();
  await expect(page.getByText('NEAR-REAL-TIME VINTAGES', {exact: true})).toBeVisible();
  await expect(page.getByText('SEA ICE ONLY', {exact: true})).toBeVisible();
  await expect(page.getByText('SYNTHETIC FIXTURE', {exact: true})).toHaveCount(2);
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

test('API documentation loads entirely offline', async ({ page }) => {
  await page.goto('/docs');
  await expect(page.getByText('/forecast/iceberg', {exact:true})).toBeVisible();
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

const formatNumber = new Intl.NumberFormat('en', {maximumFractionDigits: 1});

test('route table and replanning metrics match live API values', async ({ page }) => {
  await page.goto('/');
  const planning = page.waitForResponse((response) => new URL(response.url()).pathname === '/route/optimize'
    && response.request().postDataJSON()?.vessel === 'ice-capable');
  await page.getByLabel('Vessel profile').selectOption('ice-capable');
  const planResponse = await planning;
  expect(planResponse.ok()).toBeTruthy();
  const {routes} = await planResponse.json() as {routes: Record<RouteMode, Route & {vessel_id: string}>};
  for (const [mode, label] of Object.entries({
    balanced: 'Balanced', fast: 'Fastest', safer: 'Lower exposure', fuel: 'Fuel-aware',
  })) {
    const route = routes[mode as RouteMode];
    expect(route.vessel_id).toBe('ice-capable');
    const row = page.getByRole('row').filter({has: page.getByRole('button', {name: label, exact: true})});
    await expect(row.getByRole('cell')).toHaveText([
      label, formatNumber.format(route.distance_km) + ' km', formatNumber.format(route.eta_hours) + ' h',
      formatNumber.format(route.fuel_index), formatNumber.format(route.expected_exposure!),
      formatNumber.format(route.tail_exposure!), String(route.warnings.length),
    ]);
  }
  const replan = page.waitForResponse((response) => new URL(response.url()).pathname === '/route/replan');
  await page.getByLabel('Replay event').selectOption('stale');
  await page.getByRole('button', {name: 'Apply simulated update'}).click();
  const replanResponse = await replan;
  expect(replanResponse.ok()).toBeTruthy();
  expect(replanResponse.request().postDataJSON().route_id).toBe(routes.balanced.route_id);
  const trace = await replanResponse.json() as Trace;
  expect(trace.decision).toBe('retain');
  expect(trace.route?.departs_at).toBe(routes.balanced.departs_at);
  await expect(page.getByText('ROUTE RETAINED')).toBeVisible();
  await expect(page.locator('.active-summary')).toContainText(formatNumber.format(trace.route!.tail_exposure!));
});

test('map inspector uses the backend value for the selected SIC layer', async ({ page }) => {
  await page.goto('/');
  const forecast = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === '/environment' && url.searchParams.get('hour') === '24';
  });
  await page.getByLabel('Forecast timeline').fill('24');
  const response = await forecast;
  expect(response.ok()).toBeTruthy();
  const env = await response.json() as Environment;
  const date = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'UTC', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
  });
  await expect(page.locator('.timeline-valid')).toContainText(date.format(new Date(env.meta.valid_time)));
  const cell = env.cells.find((item) => item.row === 7 && item.column === 13)!;
  const observed = formatNumber.format(cell.observed_sic! * 100) + '%';
  const predicted = formatNumber.format(cell.forecast_sic! * 100) + '%';
  expect(observed).not.toBe(predicted);
  const canvas = page.getByLabel('Polar-stereographic forecast grid with selected navigation routes');
  const box = (await canvas.boundingBox())!;
  const width = env.x_m.length, height = env.y_m.length;
  const tile = Math.min((box.width - 58) / width, (box.height - 70) / height);
  await canvas.click({position: {
    x: (box.width - width * tile) / 2 + (cell.column + .5) * tile,
    y: (box.height - height * tile) / 2 + (height - cell.row - .5) * tile,
  }});
  const inspector = page.locator('.map-footer');
  await expect(inspector).toContainText('R7 · C13');
  await expect(inspector).toContainText('Forecast SIC ' + predicted);
  await page.getByLabel('Map layer').selectOption('observed');
  await expect(inspector).toContainText('Observed SIC ' + observed);
});

test('recovers when the initial forecast fails before a departure is known', async ({page}) => {
  const forecast = '**/environment?**';
  await page.route(forecast, route => route.fulfill({status: 503, json: {detail: 'Forecast unavailable'}}));
  await page.goto('/');
  await expect(page.getByRole('alert').filter({hasText: 'Forecast unavailable'})).toBeVisible();
  await expect(page.getByText('Computing route alternatives…')).toHaveCount(0);
  await expect(page.getByRole('button', {name: 'Compute routes'})).toBeDisabled();
  await page.unroute(forecast);
  await page.getByRole('button', {name: 'Retry forecast'}).click();
  await expect(page.getByRole('row').filter({hasText: 'Balanced'})).toContainText('km');
});
