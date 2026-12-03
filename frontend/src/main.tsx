import {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {PolarMap} from './Map';
import {Research} from './Research';
import {Observation} from './Observation';
import {Voyage} from './Voyage';
import {
  api, COLORS, displayDate, modes, number, routeNames, type Case, type Cell, type CellId,
  type Environment, type Field, type Icebergs, type Method, type Quality, type Route,
  type RouteMode, type Trace, type Vessel,
} from './types';
import './style.css';

const fieldNames: Record<Field, string> = {
  forecast: 'Forecast sea ice', observed: 'Observed sea ice', hazard: 'Hazard event frequency',
  quality: 'Evidence quality', age: 'Observation age', spread: 'SIC ensemble spread',
};
const qualityNames: Record<Quality, string> = {
  OBSERVED_ASSESSED: 'Observed / assessed', FORECAST_ASSESSED: 'Forecast / assessed',
  LOW_CONFIDENCE: 'Low confidence', INSUFFICIENT_EVIDENCE: 'Insufficient evidence',
};
const reasonNames: Record<string, string> = {
  CORRIDOR_INFEASIBLE_OR_UNSUPPORTED: 'Existing corridor infeasible or unsupported',
  EXPECTED_EXPOSURE_INCREASED: 'Expected exposure increased',
  TAIL_EXPOSURE_INCREASED: 'Tail exposure increased',
  UNCERTAINTY_EXPANDED: 'Uncertainty expanded',
  EVIDENCE_DETERIORATED: 'Evidence deteriorated',
};
const cases: Record<Exclude<Case, 'initial'>, string> = {
  update: 'Correct iceberg position', withheld: 'Withhold sea-ice observations', stale: 'Age iceberg observations',
};
const percent = (value: number | null) => value === null ? 'Unavailable' : number(value * 100) + '%';
const departureHours = [2, 4, 8, 12, 18, 24];

function App() {
  const [sourceBundle, setSourceBundle] = useState(false);
  const [tab, setTab] = useState<'navigation' | 'research' | 'voyage'>('navigation');
  const [env, setEnv] = useState<Environment | null>(null);
  const [icebergs, setIcebergs] = useState<Icebergs | null>(null);
  const [routes, setRoutes] = useState<Partial<Record<RouteMode, Route>>>({});
  const [trace, setTrace] = useState<Trace | null>(null);
  const [showIcebergs, setShowIcebergs] = useState(true);
  const [field, setField] = useState<Field>('forecast');
  const [opacity, setOpacity] = useState(1);
  const [mapPending, setMapPending] = useState(true);
  const [routeMs, setRouteMs] = useState<number>();
  const [hour, setHour] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [vessel, setVessel] = useState<Vessel>('research');
  const [method, setMethod] = useState<Method>('coupled');
  const [selected, setSelected] = useState<RouteMode>('balanced');
  const [start, setStart] = useState<CellId>([7, 2]);
  const [goal, setGoal] = useState<CellId>([7, 21]);
  const [initialIssue, setInitialIssue] = useState<string>();
  const [departure, setDeparture] = useState<string>();
  const [inspected, setInspected] = useState<CellId | null>(null);
  const [pick, setPick] = useState<'start' | 'goal' | null>(null);
  const [scenario, setScenario] = useState<Case>('initial');
  const [change, setChange] = useState<Exclude<Case, 'initial'>>('update');
  const [routePending, setRoutePending] = useState(false);
  const [updatePending, setUpdatePending] = useState(false);
  const [requestId, setRequestId] = useState(0);
  const [forecastRequestId, setForecastRequestId] = useState(0);
  const [mapError, setMapError] = useState('');
  const [routeError, setRouteError] = useState('');
  const departures = initialIssue ? departureHours.map((h) => (
    new Date(Date.parse(initialIssue) + h * 3_600_000).toISOString()
  )) : [];
  const departureTime = departure ?? departures[1];

  useEffect(() => {
    const controller = new AbortController();
    api<{source_bundle: boolean}>('/health', undefined, controller.signal)
      .then((health) => setSourceBundle(health.source_bundle))
      .catch(() => {});
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => setHour((h) => (h + 2) % 74), 650);
    return () => window.clearInterval(timer);
  }, [playing]);

  useEffect(() => {
    const controller = new AbortController();
    setMapPending(true); setMapError('');
    const params = new URLSearchParams({case: scenario, vessel, method, hour: String(hour)});
    Promise.all([
      api<Environment>('/environment?' + params, undefined, controller.signal),
      api<Icebergs>('/icebergs?' + params, undefined, controller.signal),
    ]).then(([e, i]) => {
      if (controller.signal.aborted) return;
      setEnv(e); setIcebergs(i); setMapPending(false);
      if (scenario === 'initial') setInitialIssue(e.meta.issue_time);
    })
      .catch((error: Error) => {if (!controller.signal.aborted) {setMapError(error.message); setMapPending(false); setEnv(null); setIcebergs(null);}});
    return () => controller.abort();
  }, [scenario, method, hour, vessel, forecastRequestId]);

  useEffect(() => {
    if (!departureTime) return;
    const controller = new AbortController();
    const started = performance.now();
    setRoutePending(true);
    setRouteError('');
    setTrace(null);
    setScenario('initial');
    api<{routes: Record<RouteMode, Route>}>('/route/optimize', {
      start, goal, vessel, method, departure_time: departureTime,
    }, controller.signal).then((result) => {
      if (controller.signal.aborted) return;
      setRoutes(result.routes); setRoutePending(false); setRouteMs(performance.now() - started);
    }).catch((error: Error) => {
      if (!controller.signal.aborted) {
        setRouteError(error.message); setRoutes({}); setRoutePending(false);
      }
    });
    return () => controller.abort();
  }, [start, goal, vessel, method, departureTime, requestId]);

  const active = routes[selected];
  const displayed = trace ? trace.route : active;
  const inspectedCell = env?.cells.find((cell) => cell.row === inspected?.[0] && cell.column === inspected?.[1]);
  const inputsDisabled = updatePending || !!trace;

  async function replan() {
    if (!active) return;
    setUpdatePending(true);
    setRouteError('');
    try {
      const result = await api<Trace>('/route/replan', {route_id: active.route_id, case: change});
      setScenario(change);
      setHour(0);
      setPlaying(false);
      setTrace(result);
      if (change === 'withheld') setField('quality');
    } catch (error) {
      setRouteError((error as Error).message);
    } finally {
      setUpdatePending(false);
    }
  }

  function setCell(cell: Cell) {
    if (pick && !inputsDisabled) {
      if (cell.land || cell.restricted) {setRouteError('Choose a grid cell outside land and restrictions.'); return;}
      if (pick === 'start') setStart([cell.row, cell.column]);
      else setGoal([cell.row, cell.column]);
      setPick(null);
    }
    setInspected([cell.row, cell.column]);
  }

  return <>
    <header className="top">
      <div className="brand"><span className="brand-mark" aria-hidden="true">✳</span><div>
        <strong>PolaRIS</strong><small>ANTARCTIC NAVIGATION</small>
      </div></div>
      <nav aria-label="Dashboard views">
        <button aria-current={tab === 'navigation' ? 'page' : undefined} onClick={() => setTab('navigation')}>Navigation</button>
        <button aria-current={tab === 'voyage' ? 'page' : undefined} onClick={() => setTab('voyage')}>Voyage replay</button>
        <button aria-current={tab === 'research' ? 'page' : undefined} onClick={() => setTab('research')}>Research</button>
      </nav>
      <div className="top-status"><span className="badge amber"><span className="status-dot" /> OFFLINE SIMULATION</span>
        {sourceBundle && <a href="/source-bundle" download>Download source bundle</a>}
      </div>
    </header>
    {tab === 'research' ? <Research /> : tab === 'voyage' ? <Voyage /> : <main className="workspace">
      <div className="heading">
        <div><div className="eyebrow">ANTARCTIC DECISION SUPPORT</div><h1>Navigation command center</h1></div>
        <div className="issue"><small>FORECAST ISSUE · UTC</small><strong>{displayDate(env?.meta.issue_time)}</strong></div>
      </div>
      <div className="layout">
        <section className="panel map-panel" aria-label="Antarctic conditions">
          <header className="map-head">
            <div><h2>Weddell Sea corridor</h2><p>25 km projected grid · Synthetic observations</p></div>
            <div className="field-control"><label className="sr-only" htmlFor="layer">Map layer</label>
              <select id="layer" value={field} onChange={(e) => setField(e.target.value as Field)}>
                {Object.entries(fieldNames).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select></div>
          </header>
          {mapError && <p className="notice" role="alert">{mapError} <button onClick={() => setForecastRequestId(n => n + 1)}>Retry forecast</button></p>}
          {mapPending && <p className="map-loading" role="status">Loading forecast layers…</p>}
          <PolarMap env={mapPending ? null : env} icebergs={mapPending ? null : icebergs} opacity={opacity} routes={routePending ? {} : routes} selected={selected}
            prior={trace ? active ?? null : null} updated={trace?.route ?? null} field={field}
            showIcebergs={showIcebergs} hour={hour} start={start} goal={goal} selectedCell={inspectedCell ?? null}
            onCell={setCell} picking={!!pick} />
          <div className="timeline">
            <button className="play" aria-label={playing ? 'Pause forecast' : 'Play forecast'}
              onClick={() => setPlaying(!playing)}>{playing ? 'Ⅱ' : '▶'}</button>
            <div className="slider">
              <label htmlFor="hour">Forecast timeline <strong>+{hour} h</strong></label>
              <input type="range" id="hour" min={0} max={72} step={2} value={hour}
                onChange={(event) => {setPlaying(false); setHour(Number(event.target.value));}} />
              <div className="ticks"><span>0 h</span><span>24 h</span><span>48 h</span><span>72 h</span></div>
            </div>
            <div className="timeline-valid"><small>VALID AT</small><strong>{displayDate(env?.meta.valid_time)}</strong></div>
          </div>
          <div className="map-footer">
            <label className="check"><input type="checkbox" checked={showIcebergs}
              onChange={(e) => setShowIcebergs(e.target.checked)} /> Iceberg ensembles</label>
            <label className="check">Layer opacity <input type="range" min={0.2} max={1} step={0.1} value={opacity} onChange={(e) => setOpacity(Number(e.target.value))} /></label>
            {!mapPending && inspectedCell ? <span>R{inspectedCell.row} · C{inspectedCell.column} &nbsp;
              <b>{qualityNames[inspectedCell.quality]}</b> &nbsp;
              {field === 'observed' ? 'Observed SIC ' + percent(inspectedCell.observed_sic)
                : 'Forecast SIC ' + percent(inspectedCell.forecast_sic)}
              {inspectedCell.sic_age_hours === null ? '' : ' · age ' + inspectedCell.sic_age_hours + ' h'}
              {field === 'hazard' ? ' · threshold ' + percent(inspectedCell.hazard_frequency) : ''}
              {(field === 'forecast' || field === 'spread') && inspectedCell.sic_spread !== null
                ? ' · member SD ' + percent(inspectedCell.sic_spread) : ''}
            </span> : <span>Select a grid cell to inspect its evidence.</span>}
          </div>
          <details className="forecast-details"><summary>Data provenance and layer availability</summary>
            <p>Regional simulation · {env?.meta.dataset_id ?? 'Source unavailable'} · model {env?.meta.model_id ?? 'unavailable'}.</p>
            <p>Source cutoff {displayDate(env?.meta.source_cutoff)}. “Observed” ice is a simulated input grid. Spread is member standard deviation. Operational calibration remains unestablished.</p>
            <p>The map shows a local polar grid. Wind and current forcing contribute to the forecast but this map API supplies no vector layers.</p>
          </details>
        </section>

        <aside aria-label="Route settings and update">
          <section className="panel settings">
            <header><h2>Route planner</h2><span className="subtle">PRE-DEPARTURE</span></header>
            <label htmlFor="vessel">Vessel profile</label>
            <select id="vessel" value={vessel} disabled={inputsDisabled}
              onChange={(e) => setVessel(e.target.value as Vessel)}>
              <option value="research">Research vessel</option><option value="ice-capable">Ice-capable vessel</option>
            </select>
            <div className="endpoint-row">
              <button className={pick === 'start' ? 'picking' : ''} disabled={inputsDisabled}
                onClick={() => setPick(pick === 'start' ? null : 'start')}>
                <span className="endpoint-mark">A</span><span><small>Origin</small><strong>R{start[0]} · C{start[1]}</strong></span>
              </button>
              <button className={pick === 'goal' ? 'picking' : ''} disabled={inputsDisabled}
                onClick={() => setPick(pick === 'goal' ? null : 'goal')}>
                <span className="endpoint-mark">B</span><span><small>Destination</small><strong>R{goal[0]} · C{goal[1]}</strong></span>
              </button>
            </div>
            {pick && <p className="notice">Choose the {pick === 'start' ? 'origin' : 'destination'} on the map.</p>}
            <div className="settings-pair">
              <div><label htmlFor="pairing">Scenarios</label>
                <select id="pairing" value={method} disabled={inputsDisabled}
                  onChange={(e) => setMethod(e.target.value as Method)}>
                  <option value="coupled">Coupled</option><option value="independent">Independent</option>
                  <option value="deterministic">Deterministic</option>
                </select>
              </div>
              <div><label htmlFor="departure">Departure (UTC)</label>
                <select id="departure" value={departureTime ?? ''} disabled={inputsDisabled || !initialIssue}
                  onChange={(e) => setDeparture(e.target.value)}>
                  {departures.map((time) => <option value={time} key={time}>{displayDate(time)}</option>)}
                </select>
              </div>
            </div>
            <div className="active-summary">
              <div><small>{trace ? 'UPDATE DECISION' : 'SELECTED ROUTE'}</small>
                <strong><i style={{background: COLORS[selected]}} />{routeNames[selected]}</strong></div>
              <div><small>ETA</small><strong>{routePending || !displayed ? '—' : number(displayed.eta_hours) + ' h'}</strong></div>
              <div><small>CVaR 90%</small><strong>{routePending ? '—' : number(displayed?.tail_exposure)}</strong></div>
            </div>
            {env?.vessels.filter((item) => item.id === vessel).map((item) => <p className="notice" key={item.id}>
              {item.speed_kmh} km/h top speed · {item.clearance_km} km iceberg clearance · SIC limit {percent(item.ice_limit)}
            </p>)}
            {!routePending && displayed && <>
              <p className="notice">Ranked for {routeNames[selected].toLowerCase()} within the feasible candidate set.
                {displayed.warnings.length ? ' Review evidence warnings before interpreting exposure.' : ' No route evidence warnings.'}</p>
              <details className="notice"><summary>Route details and warnings</summary>
                <p>Forecast issue {displayDate(displayed.forecast_issue_time)} · {trace ? 'Updated route' : `Request round trip ${number(routeMs, 0)} ms`}</p>
                {displayed.warnings.map((warning) => <p key={warning}>{warning.toLowerCase().replaceAll('_', ' ')}</p>)}
              </details>
              <button className="reset" onClick={() => {
                const url = URL.createObjectURL(new Blob([JSON.stringify(displayed, null, 2)], {type: 'application/json'}));
                const link = document.createElement('a');
                link.href = url; link.download = `polaris-${displayed.route_id}.json`; link.click();
                window.setTimeout(() => URL.revokeObjectURL(url), 1000);
              }}>Export selected route</button>
            </>}
            {routePending && <p className="notice" role="status">Computing route alternatives…</p>}
            <button className="reset" disabled={inputsDisabled || routePending || !departureTime} onClick={() => setRequestId((n) => n + 1)}>Compute routes</button>
            {routeError && <p className="notice error" role="alert">{routeError}</p>}
          </section>
          <section className="panel update">
            <header><h2>Environmental update</h2></header>
            {!trace ? <>
              <label htmlFor="update-event">Replay event</label>
              <select id="update-event" value={change} disabled={updatePending}
                onChange={(e) => setChange(e.target.value as Exclude<Case, 'initial'>)}>
                {Object.entries(cases).map(([key, title]) => <option value={key} key={key}>{title}</option>)}
              </select>
              <button className="primary" disabled={updatePending || routePending || !active} onClick={replan}>
                {updatePending ? 'Evaluating update…' : 'Apply simulated update'} <span aria-hidden="true">→</span>
              </button>
            </> : <>
              <div role="status" className="trace-status"><span className="badge amber">
                {trace.decision === 'switch' ? 'ROUTE SWITCHED' : trace.decision === 'retain' ? 'ROUTE RETAINED' : 'ABSTAINED'}
              </span><span>{trace.triggered ? 'Triggered' : 'Below threshold'}</span></div>
              <p className="notice">{trace.reason}</p>
              {trace.scenario_event === 'iceberg_position_correction' && <p className="notice">
                This simulated observation corrects a 100 km track initialization error.
              </p>}
              {trace.tail_delta !== null && <p className="notice">
                Original corridor CVaR change <b>{trace.tail_delta >= 0 ? '+' : ''}{number(trace.tail_delta)}</b>
              </p>}
              {trace.trigger_conditions.map((reason) => <p className="trace-item" key={reason}>{reasonNames[reason] ?? reason}</p>)}
              {trace.counterfactuals.length > 0 && <div className="counterfactual">
                <h3>Counterfactual replay</h3>
                {trace.counterfactuals.map((item) => <div key={item.held_component}>
                  <span>Hold {item.held_component.replace('_', ' ')} fixed</span>
                  <b>{item.would_switch ? 'Switch' : 'Keep corridor'}</b>
                </div>)}
              </div>}
              <button className="reset" onClick={() => {setScenario('initial'); setTrace(null); setHour(0); setRequestId((n) => n + 1);}}>
                Reset replay
              </button>
            </>}
          </section>
        </aside>
      </div>
      <section className="panel comparisons">
        <header><div><h2>Route alternatives</h2>
          <p>{trace ? 'Original alternatives · updated path shown on the map' : 'Select a route to inspect it on the map'}</p></div>
          <span className="subtle">EXPOSURE IN SEVERITY-HOURS</span></header>
        <div className="table-scroll"><table>
          <thead><tr><th>Objective</th><th>Distance</th><th>ETA</th><th>Fuel index</th>
            <th>Expected exposure</th><th>CVaR 90%</th><th>Evidence warnings</th></tr></thead>
          <tbody>{modes.map((mode) => {
            const route = routePending ? null : routes[mode];
            return <tr key={mode} className={selected === mode ? 'selected' : ''}>
              <td><button aria-pressed={selected === mode} onClick={() => setSelected(mode)} disabled={inputsDisabled}>
                <i style={{background: COLORS[mode]}} />{routeNames[mode]}</button></td>
              <td>{route ? number(route.distance_km) + ' km' : '—'}</td>
              <td>{route ? number(route.eta_hours) + ' h' : '—'}</td>
              <td>{number(route?.fuel_index)}</td><td>{number(route?.expected_exposure)}</td>
              <td>{number(route?.tail_exposure)}</td><td>{route ? route.warnings.length : '—'}</td>
            </tr>;
          })}</tbody>
        </table></div>
        <footer>Tracked large icebergs only. Relative fuel and scenario exposure are research indices. Regional research decision support.</footer>
      </section>
      {!routePending && active && !trace && method !== 'deterministic' && <Observation
        key={active.route_id} request={{start, goal, vessel, method, departure_time: departureTime}} />}
    </main>}
  </>;
}

createRoot(document.getElementById('root')!).render(<App />);
