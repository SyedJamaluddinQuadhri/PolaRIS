import { expect, test } from '@playwright/test';

test('live API keeps forecast, evidence, route and report provenance aligned', async ({ request }) => {
  const health = await request.get('/health');
  expect(health.ok()).toBeTruthy();
  expect(await health.json()).toMatchObject({status: 'ok', mode: 'offline-synthetic-fixture'});
  const schema = await request.get('/openapi.json');
  expect(schema.ok()).toBeTruthy();
  expect((await schema.json()).paths).toHaveProperty('/route/replan');

  const products = await Promise.all([
    request.post('/scenarios/build', {data: {method: 'independent'}}),
    request.post('/forecast/sea-ice', {data: {method: 'independent', hour: 24, include_members: true}}),
    request.post('/forecast/iceberg', {data: {method: 'independent', hour: 24}}),
    request.get('/icebergs?method=independent&hour=24'),
    request.get('/environment?method=independent&hour=24'),
    request.get('/quality?method=independent&hour=24&row=7&column=13'),
    request.post('/hazard/build', {data: {method: 'independent', hour: 24, row: 7, column: 13}}),
  ]);
  for (const response of products) expect(response.ok(), response.url()).toBeTruthy();
  const [scenarios, sic, icebergForecast, icebergTrack, env, quality, hazard] = await Promise.all(
    products.map((response) => response.json()),
  );
  const cell = env.cells.find((item: {row: number; column: number}) => item.row === 7 && item.column === 13);
  expect(Object.keys(sic.members).sort()).toEqual([...scenarios.member_ids].sort());
  expect(sic.meta.scenario_set_id).toBe(scenarios.scenario_set_id);
  expect(sic.meta.valid_time).toBe(env.meta.valid_time);
  expect(icebergForecast).toEqual(icebergTrack);
  expect(cell.forecast_sic).toBeCloseTo(sic.mean[7][13], 10);
  expect(cell.hazard_frequency).toBe(hazard.event_frequency);
  expect(cell.quality).toBe(quality.status);
  expect(hazard.evidence).toEqual(quality);
  expect([sic.meta.run_mode, hazard.provenance, scenarios.provenance]).toEqual([
    'synthetic-fixture', 'synthetic-fixture', 'synthetic-fixture',
  ]);

  const planning = await request.post('/route/optimize', {data: {vessel: 'ice-capable'}});
  expect(planning.ok()).toBeTruthy();
  const {routes} = await planning.json();
  const route = routes.balanced;
  const stored = await request.get('/route/' + route.route_id);
  expect(stored.ok()).toBeTruthy();
  expect(await stored.json()).toEqual(route);
  expect(route.vessel_id).toBe('ice-capable');
  expect(route.path[0].valid_time).toBe(route.departs_at);
  expect(route.path.at(-1).valid_time).toBe(route.arrives_at);
  const replay = await request.post('/route/replan', {data: {case: 'withheld', route_id: route.route_id}});
  expect(replay.ok()).toBeTruthy();
  expect((await replay.json()).route.departs_at).toBe(route.departs_at);
  const voi = await request.post('/observations/value', {data: {}});
  expect(voi.ok()).toBeTruthy();
  expect((await voi.json()).provenance).toBe('experimental-synthetic-voi');

  for (const [id, provenance] of Object.entries({
    'historical-baselines': 'archival-observation-date',
    'prescribed-iceberg-drift': 'prescribed-forcing',
    'issue-time-sic': 'issue-time-realistic',
    'issue-time-sic-routes': 'issue-time-realistic',
    'synthetic-ablations': 'synthetic-fixture',
    'route-benchmarks': 'synthetic-fixture',
    'voi-control': 'synthetic-fixture',
  })) {
    const response = await request.get('/model/' + id);
    expect(response.ok(), id).toBeTruthy();
    const value = await response.json();
    expect(value.provenance).toBe(provenance);
    expect(value.report).not.toBeNull();
  }
});

test('live API rejects invalid times, unsupported requests and missing resources', async ({ request }) => {
  const checks = [
    {url: '/environment?hour=1', status: 422},
    {url: '/quality?row=-1&column=2', status: 422},
    {url: '/icebergs?hour=74', status: 422},
    {url: '/model/missing', status: 404},
    {url: '/route/00000000000000000000', status: 404},
    {url: '/forecast/sea-ice', data: {hour: -2}, status: 422},
    {url: '/forecast/iceberg', data: {case: 'missing'}, status: 422},
    {url: '/scenarios/build', data: {method: 'missing'}, status: 422},
    {url: '/hazard/build', data: {}, status: 422},
    {url: '/hazard/build', data: {row: 7, column: 13, scenario_set_id: 'mismatch'}, status: 409},
    {url: '/route/optimize', data: {vessel: 'missing'}, status: 422},
    {url: '/route/optimize', data: {departure_time: '2024-09-15T16:01:00Z'}, status: 422},
    {url: '/route/optimize', data: {start: [7, 2], goal: [7, 2]}, status: 422},
    {url: '/route/optimize', data: {departure_hour: 72}, status: 409},
    {url: '/route/replan', data: {route_id: 'malformed'}, status: 422},
    {url: '/route/replan', data: {route_id: '00000000000000000000'}, status: 404},
    {url: '/observations/value', data: {method: 'deterministic'}, status: 422},
    {url: '/observations/value', data: {departure_hour: 72}, status: 409},
  ];
  for (const {url, data, status} of checks) {
    const response = data === undefined ? await request.get(url) : await request.post(url, {data});
    expect(response.status(), url).toBe(status);
    expect(await response.json(), url).toHaveProperty('detail');
  }
});
