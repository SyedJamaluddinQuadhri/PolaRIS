import {useEffect, useRef, useState} from 'react';
import {api, displayDate, number, type CellId} from './types';

const policies = {
  S0: 'Deterministic fixed route', S1: 'Independent uncertainty', S2: 'Coupled uncertainty',
  S3: 'Evidence-aware fixed route', S4: 'Periodic review without acquisition', S5: 'Full system with acquisition',
};
type System = keyof typeof policies;
const episodes = [
  {id: 0, title: 'Stable corridor', description: 'Compare policies in stable conditions and inspect why the recorded simulation made no observation request.'},
  {id: 12, title: 'Shared forcing', description: 'Compare independent and coupled route histories on the same synthetic environmental world.'},
  {id: 16, title: 'Missing sea-ice evidence', description: 'Compare S4 and S5. Follow an observation hold and see when a simulated SIC product restores evidence.'},
  {id: 22, title: 'Iceberg observation and route switch', description: 'Follow a simulated iceberg request, its release, and the resulting suffix change.'},
  {id: 20, title: 'Unavailable observation', description: 'Inspect how the voyage handles a request that returns no usable product.'},
  {id: 36, title: 'Incomplete voyage', description: 'Step through a biased forecast episode that ends without reaching the destination.'},
  {id: 49, title: 'Forecast service outage', description: 'Follow explicit forecast-unavailable states and recovery as later cycles arrive.'},
];
type Risk = {eta_hours: number; expected_exposure: number | null; tail_exposure: number | null; warnings: string[]};
type Event = {
  utc: string; hour: number; end_hour: number; position: CellId; next_position: CellId;
  active: CellId[] | null; candidates: CellId[][]; remaining_km: number; forecast_issue: number | null;
  forecast_available: number | null; forecast_risk: Risk | null; status: string; triggers: string[];
  source_advisory: string | null; switched: boolean; realized_exposure: number;
  predicted_score_gain: number | null; compute_proxy_hours: number | null;
};
type Score = {
  gross: number; gross_with_support: number; net: number; cost: number; delay_h: number;
  posterior: {predictive: number[]};
};
type Observation = {
  opportunity_hour?: number; decision_hour?: number; release_hour?: number; release_utc?: string;
  request?: string | null; status?: string; scores?: Record<string, Score>; updated_route?: CellId[];
  provenance?: {source: string; observed: string; released: string}; evidence_after?: string[];
};
type VoyageLog = {
  completed: boolean; total: number; distance_km: number; elapsed_hours: number; exposure: number;
  waiting_hours: number; switches: number; reviews: number; events: Event[]; observation: Observation;
};
type Replay = {family: string; provenance: string; seed: number[]; system: System; voyage: VoyageLog};
const observations: Record<string, string> = {
  O1: 'Sea ice', O2: 'Iceberg position', O3: 'Wind', O4: 'Ocean currents', O5: 'Sea ice and iceberg position',
};
const readable = (value: string) => value.toLowerCase().replaceAll('_', ' ');

function ReplayMap({log, step}: {log: VoyageLog; step: number}) {
  const node = useRef<HTMLCanvasElement>(null);
  const event = log.events[step];
  const position = event?.position ?? log.events.at(-1)!.next_position;
  const delivered = log.observation.decision_hour === event?.hour ? log.observation.updated_route : undefined;
  useEffect(() => {
    const canvas = node.current!;
    const ctx = canvas.getContext('2d')!;
    const w = canvas.width, h = canvas.height, cell = 76;
    const point = ([row, col]: CellId) => [w / 2 + (col - 2.5) * cell, h / 2 + (1.5 - row) * cell] as const;
    const line = (path: CellId[], color: string, dash: number[] = []) => {
      if (!path.length) return;
      ctx.beginPath(); ctx.moveTo(...point(path[0]));
      for (const pos of path.slice(1)) ctx.lineTo(...point(pos));
      ctx.strokeStyle = color; ctx.lineWidth = 4; ctx.setLineDash(dash); ctx.stroke(); ctx.setLineDash([]);
    };
    ctx.fillStyle = '#0a192b'; ctx.fillRect(0, 0, w, h);
    for (let row = 0; row < 4; row++) for (let col = 0; col < 6; col++) {
      const [x, y] = point([row, col]);
      ctx.strokeStyle = '#2b4259'; ctx.lineWidth = 1; ctx.strokeRect(x - cell / 2, y - cell / 2, cell, cell);
    }
    if (event?.active) line(event.active, '#869bb2', [7, 7]);
    if (delivered) line(delivered, '#ffd698');
    else if (event?.switched) line([event.position, event.next_position], '#ffd698');
    line([log.events[0].position, ...log.events.slice(0, step).map((entry) => entry.next_position)], '#75d9f7');
    for (const [loc, title, color] of [
      [[2, 5] as CellId, 'Destination', '#e7eef6'], [position, 'Vessel', '#caf6ad'],
    ] as const) {
      const [x, y] = point(loc);
      ctx.fillStyle = color; ctx.beginPath(); ctx.arc(x, y, 8, 0, Math.PI * 2); ctx.fill();
      ctx.font = '17px system-ui';
      ctx.fillText(title, x - 23, y + (title === 'Vessel' ? 30 : -18));
    }
  }, [log, step, position, delivered, event]);
  return <canvas className="voyage-map" width={540} height={350} ref={node}
    aria-label={`Projected voyage grid. Vessel at row ${position[0]}, column ${position[1]}. Destination row 2, column 5.`} />;
}

export function Voyage() {
  const [episode, setEpisode] = useState(0);
  const [system, setSystem] = useState<System>('S5');
  const [replays, setReplays] = useState<Replay[]>([]);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const selected = episodes.find((item) => item.id === episode)!;
  const replay = replays.find((item) => item.system === system);
  const log = replay?.voyage;
  const last = log?.events.length ?? 0;
  const step = Math.min(index, last);
  const event = log?.events[step];
  const obs = log?.observation;
  const clock = event?.hour ?? log?.elapsed_hours ?? 0;
  const scores = obs?.opportunity_hour !== undefined && clock >= obs.opportunity_hour ? obs.scores : undefined;
  const productDelivered = obs?.decision_hour !== undefined && clock >= obs.decision_hour;
  const [inspectObservation, setInspectObservation] = useState(false);
  const resultVisible = last > 0 && step === last;

  useEffect(() => {
    const controller = new AbortController();
    Promise.all((Object.keys(policies) as System[]).map((id) =>
      api<Replay>(`/validation/integrated/${episode}/${id}`, undefined, controller.signal)
        .then((value) => {
          if (value?.system !== id || !Array.isArray(value.voyage?.events) || !value.voyage.events.length)
            throw new Error('Unexpected voyage replay response.');
          return value;
        }))).then((rows) => {if (!controller.signal.aborted) setReplays(rows);})
      .catch((e: Error) => {if (!controller.signal.aborted) setError(e.message);});
    return () => controller.abort();
  }, [episode, retry]);

  useEffect(() => {
    if (!playing || step >= last) return;
    const timer = window.setTimeout(() => {
      setIndex(step + 1);
      if (step + 1 === last) setPlaying(false);
    }, 900 / speed);
    return () => window.clearTimeout(timer);
  }, [playing, last, step, speed]);

  function reset() {setPlaying(false); setIndex(0); setInspectObservation(false);}
  function changeEpisode(id: number) {setEpisode(id); setReplays([]); setError(''); reset();}

  return <main className="workspace voyage">
    <div className="heading"><div><div className="eyebrow">WEDDELL SEA · CONTROLLED SIMULATION</div>
      <h1>Voyage replay</h1></div></div>
    <section className="panel voyage-selector" aria-label="Replay selection">
      <label>Demo scenario<select value={episode} onChange={(e) => changeEpisode(Number(e.target.value))}>
        {episodes.map((item) => <option value={item.id} key={item.id}>{item.title}</option>)}
      </select></label>
      <label>Navigation policy<select value={system} onChange={(e) => {setSystem(e.target.value as System); reset();}}>
        {Object.entries(policies).map(([id, label]) => <option key={id} value={id}>{id} · {label}</option>)}
      </select></label>
      <p>{selected.description}</p>
    </section>
    {error ? <div role="alert" className="notice error">{error} <button className="reset" onClick={() => {setError(''); setRetry(retry + 1);}}>Retry voyage</button></div>
      : !log ? <p className="notice" role="status">Loading saved voyage histories…</p> : <>
      <div className="layout voyage-layout">
        <section className="panel report">
          <header><h2>Vessel progression</h2><span className="badge">25 km grid · EPSG:3031</span></header>
          <ReplayMap log={log} step={step} />
          <p>Blue · Executed track &nbsp; Dashed · Prior commitment &nbsp; Amber · Changed segment</p>
          <div className="replay-controls">
            <button disabled={step >= last} onClick={() => setPlaying(!playing)}>{playing ? 'Pause voyage' : step ? 'Resume voyage' : 'Start voyage'}</button>
            <button disabled={step >= last} onClick={() => {setPlaying(false); setIndex(step + 1);}}>Advance one step</button>
            <button onClick={reset}>Reset voyage</button>
            <label>Speed <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
              {[.5, 1, 2, 4].map((v) => <option key={v} value={v}>{v}×</option>)}
            </select></label>
          </div>
          <label className="replay-seek">Voyage step <input type="range" min={0} max={last} value={step}
            onChange={(e) => {setPlaying(false); setIndex(Number(e.target.value));}} /></label>
        </section>
        <section className="panel report" aria-label="Decision inspector">
          <h2>Decision inspector</h2>
          <p role="status" className="decision-status">{resultVisible
            ? log.completed ? 'Destination reached' : 'Voyage ended without arrival'
            : readable(event!.status)}</p>
          <dl className="voyage-facts">
            <dt>Simulation clock</dt><dd>+{clock} h {event && `· ${displayDate(event.utc)}`}</dd>
            <dt>Forecast issue / release</dt><dd>{event?.forecast_issue == null ? 'Unavailable' : `+${event.forecast_issue} h / +${event.forecast_available} h`}</dd>
            <dt>Remaining distance</dt><dd>{number(event?.remaining_km ?? (resultVisible && log.completed ? 0 : null))} km</dd>
            <dt>Predicted CVaR₉₀</dt><dd>{number(event?.forecast_risk?.tail_exposure, 3)}</dd>
            <dt>Realized exposure so far</dt><dd>{number(log.events.slice(0, step).reduce((sum, e) => sum + e.realized_exposure, 0), 3)}</dd>
          </dl>
          {event?.forecast_risk?.warnings.map((warning) => <p key={warning}>{readable(warning)}</p>)}
          {event?.source_advisory && <p className="error">{readable(event.source_advisory)}</p>}
          {event?.triggers.map((trigger) => <p key={trigger}>{readable(trigger)}</p>)}
          {event?.predicted_score_gain != null && <p>Predicted objective gain {number(event.predicted_score_gain, 4)}</p>}
          {resultVisible && <p>Total voyage loss <b>{number(log.total, 3)}</b> proxy units · {number(log.distance_km)} km traveled</p>}
        </section>
      </div>
      <section className="panel report">
        <header><h2>Observation value</h2><span className="badge amber">SIMULATED ACQUISITION</span></header>
        {scores ? <>
          <p>{obs?.request ? `Recorded request for ${observations[obs.request]}. Scheduled release at +${obs.release_hour} h.`
            : 'The recorded policy skipped acquisition. No available candidate was selected under the modeled costs and constraints.'}</p>
          <button className="reset voyage-action" aria-expanded={inspectObservation} onClick={() => setInspectObservation(!inspectObservation)}>{inspectObservation ? 'Hide observation estimates' : 'Inspect observation estimates'}</button>
          {inspectObservation && <div className="table-scroll"><table>
            <thead><tr><th>Candidate</th><th>Gross with evidence support</th><th>Net value</th><th>Cost</th><th>Delay</th><th>Erasure probability</th></tr></thead>
            <tbody>{Object.entries(scores).map(([id, value]) => <tr className={id === obs?.request ? 'selected' : ''} key={id}>
              <td>{observations[id]}</td><td>{number(value.gross_with_support, 3)}</td><td>{number(value.net, 3)}</td>
              <td>{number(value.cost, 3)}</td><td>{value.delay_h} h</td>
              <td>{number((value.posterior.predictive.at(-1) ?? 0) * 100, 1)}%</td>
            </tr>)}</tbody>
          </table></div>}
          {productDelivered && <p role="status">{readable(obs?.status ?? 'unavailable')}
            {obs?.provenance && ` · ${obs.provenance.source} · released ${displayDate(obs.provenance.released)}`}</p>}
          {productDelivered && obs?.evidence_after?.length ? <p>Route warnings after delivery · {obs.evidence_after.map(readable).join(" · ")}</p> : null}
          <p>Estimated value and price use synthetic loss units. The recorded acquisition result becomes visible after release.</p>
        </> : <p>{resultVisible && obs?.status ? readable(obs.status) : 'No observation estimates available at this step.'}</p>}
      </section>
      <section className="panel report"><h2>Decision history</h2>
        <div className="history">{log.events.slice(0, Math.min(step + 1, last)).map((entry, i) =>
          <button className="reset" key={entry.hour} onClick={() => {setPlaying(false); setIndex(i);}}>
            +{entry.hour} h · {readable(entry.status)}{entry.switched ? ' · route switched' : ''}
          </button>)}</div>
      </section>
      <section className="panel report"><h2>Same-world comparison</h2>
        <p>Completed simulation outcomes for seed {replay.seed.join(' / ')}. Loss includes costs and a charge for incomplete voyages.</p>
        <div className="table-scroll"><table><thead><tr><th>Policy</th><th>Outcome</th><th>Elapsed</th><th>Wait</th><th>Exposure</th><th>Total loss</th></tr></thead>
          <tbody>{replays.map(({system: id, voyage: other}) => <tr className={id === system ? 'selected' : ''} key={id}>
            <td>{id} · {policies[id]}</td><td>{other.completed ? 'Arrived' : 'Incomplete'}</td><td>{other.elapsed_hours} h</td>
            <td>{other.waiting_hours} h</td><td>{number(other.exposure, 3)}</td><td>{number(other.total, 3)}</td>
          </tr>)}</tbody></table></div>
      </section>
    </>}
  </main>;
}
