import {useEffect, useState} from 'react';
import {api, type ModelReport, number} from './types';

type SicMetrics = Record<string, {
  n: number; mae: number; rmse: number; interval_80: {coverage: number};
  interval_95: {coverage: number}; ssim?: {mean: number | null};
}>;
interface Historical {
  sic_by_lead_hours: SicMetrics;
  iceberg_by_lead_hours: Record<string, {n: number; fde_km: number | null}>;
  iceberg_ade_km: number | null; iceberg_ade_complete_episodes: number;
  limitations: string[];
}
interface Trained { sic_by_lead_hours: SicMetrics }
interface Prescribed {
  observation_rows: number;
  matched_iceberg_by_lead_hours: Record<string, {
    n: number; test_icebergs: string[]; models: Record<string, {
      fde_km: number | null; calibration_n: number;
    }>;
  }>;
  limitations: string[];
}
interface IssueTimeSic {
  sic_by_lead_hours: Record<string, SicMetrics[string] & {test_issued_forecast_count: number}>;
  test_input_age_days: {min: number; median: number; max: number};
  limitations: string[];
}
interface RoutePolicy {
  issued_with_available_sic: number; planned: number; verified_sic_exposure: number;
  mean_realized_sic_exposure_index_hours: number | null;
}
interface IssueTimeRoutes {
  held_out_issues: number;
  sic_age_exclusion_hours?: number;
  summary: Record<string, {
    fast: RoutePolicy; safer: RoutePolicy;
    paired_exposure_first_minus_fast: {n: number; mean_exposure_delta_index_hours: number | null};
  }>;
  limitations: string[];
}
interface Synthetic {
  held_out_issue_blocks?: [number, number];
  variants: Record<string, {pairing: string; mean_realized_exposure: number; realized_tail_exposure: number;
    would_recommend_unsupported_route_under_policy: boolean;
    multivariate?: {energy_score: number; variogram_score: number; forecast_correlation: number}}>;
  paired_route_exposure: {B2_minus_B1_mean: number; bootstrap_95_interval: number[]};
  ensemble_coverage?: Record<string, Record<string, {
    sic: {coverage: number | null}; iceberg: {test_coverage: number; radius_km: number}
  }>>;
  exploratory_voi?: Record<string, {mean_regret: number; observations: number}>;
  limitations: string[];
}
interface RouteBenchmarks {
  coupling: {members: number; departure_lead_hours: number; paired: {
    same_selected_geometry: boolean; B2_minus_B1_mean_realized_exposure: number;
    coupling_tail_delta_on_B1_path: number | null;
  } | null}[];
  evidence: {policy_comparison: Record<string, {abstention_rate: number; false_reassurance_rate: number}>};
  exact_optimizer: {feasible_terminal_paths: number; objectives: Record<string, {relative_gap: number}>};
}
const pct = (value: number | null) => value === null ? '—' : number(value * 100, 1) + '%';

export function Research() {
  const [historical, setHistorical] = useState<Historical | null>(null);
  const [trained, setTrained] = useState<Trained | null>(null);
  const [prescribed, setPrescribed] = useState<Prescribed | null>(null);
  const [issuedSic, setIssuedSic] = useState<IssueTimeSic | null>(null);
  const [issuedRoutes, setIssuedRoutes] = useState<IssueTimeRoutes | null>(null);
  const [synthetic, setSynthetic] = useState<Synthetic | null>(null);
  const [benchmarks, setBenchmarks] = useState<RouteBenchmarks | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      api<ModelReport<Historical>>('/model/historical-baselines', undefined, controller.signal),
      api<ModelReport<Synthetic>>('/model/synthetic-ablations', undefined, controller.signal),
      api<ModelReport<Trained>>('/model/historical-temporal-cnn', undefined, controller.signal),
      api<ModelReport<Prescribed>>('/model/prescribed-iceberg-drift', undefined, controller.signal),
      api<ModelReport<IssueTimeSic>>('/model/issue-time-sic', undefined, controller.signal),
      api<ModelReport<IssueTimeRoutes>>('/model/issue-time-sic-routes', undefined, controller.signal),
      api<ModelReport<RouteBenchmarks>>('/model/route-benchmarks', undefined, controller.signal),
    ]).then(([h, s, t, p, i, r, b]) => {
      setHistorical(h.report); setSynthetic(s.report); setTrained(t.report);
      setPrescribed(p.report); setIssuedSic(i.report); setIssuedRoutes(r.report);
      setBenchmarks(b.report); setLoading(false);
    }).catch((reason: Error) => {
      if (!controller.signal.aborted) { setError(reason.message); setLoading(false); }
    });
    return () => controller.abort();
  }, []);

  return <main className="research">
    <div className="research-heading"><h1>Research validation</h1>
      <p>Frozen v2 evaluation reports for SIH26059. See the project documentation for the expanded phase experiments.</p></div>
    {loading && <div role="status">Loading evaluation reports…</div>}
    {error && <p role="alert">{error}</p>}
    {!loading && historical && <section className="panel report">
      <header><h2>Historical forecast baselines</h2><span className="badge">ARCHIVAL OBSERVATION DATES</span></header>
      <p>NOAA/NSIDC final sea-ice record and original USNIC reports in the BYU archive. August–October 2023.</p>
      <h3>Sea-ice model comparison</h3>
      <div className="table-scroll"><table><thead><tr><th>Model</th><th>Lead</th><th>Valid pixels</th><th>MAE</th>
        <th>RMSE</th><th>SSIM</th><th>80% coverage</th><th>95% coverage</th></tr></thead><tbody>
        {([{name: 'Persistence', score: historical.sic_by_lead_hours},
          ...(trained ? [{name: 'Temporal CNN', score: trained.sic_by_lead_hours}] : [])]).flatMap(({name, score}) =>
          Object.entries(score).map(([lead, item]) => <tr key={name + lead}>
            <td>{name}</td><td>{lead} h</td><td>{number(item.n, 0)}</td><td>{pct(item.mae)}</td><td>{pct(item.rmse)}</td>
            <td>{number(item.ssim?.mean, 3)}</td>
            <td>{pct(item.interval_80.coverage)}</td><td>{pct(item.interval_95.coverage)}</td>
          </tr>))}</tbody></table></div>
      <h3>Iceberg constant velocity</h3>
      <div className="table-scroll"><table><thead><tr><th>Lead</th><th>Matched reports</th><th>Mean final displacement</th></tr></thead><tbody>
        {Object.entries(historical.iceberg_by_lead_hours).map(([lead, item]) => <tr key={lead}>
          <td>{lead} h</td><td>{number(item.n, 0)}</td><td>{item.fde_km === null ? '—' : number(item.fde_km) + ' km'}</td>
        </tr>)}</tbody></table></div>
      <p>Complete-episode ADE: {historical.iceberg_ade_km === null ? 'Unavailable' : number(historical.iceberg_ade_km) + ' km'}
        {' '}({historical.iceberg_ade_complete_episodes} complete 24/48/72 h episodes).</p>
      <ul>{historical.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>}
    {!loading && prescribed && <section className="panel report">
      <header><h2>Iceberg drift hindcast</h2><span className="badge">PRESCRIBED FORCING</span></header>
      <p>{prescribed.observation_rows} direct scatterometer positions from August–October 2023.
        Each model was evaluated on the same exact reports at each lead.</p>
      <div className="table-scroll"><table><thead><tr><th>Lead</th><th>Matched test cases</th>
        <th>Initial position</th><th>Constant velocity</th><th>GLORYS current</th>
        <th>Current and 2% ERA5 windage</th></tr></thead><tbody>
        {Object.entries(prescribed.matched_iceberg_by_lead_hours).map(([lead, item]) => <tr key={lead}>
          <td>{lead} h</td><td>{item.n}</td>
          {['position_persistence', 'constant_velocity', 'current_only', 'wind_current'].map((model) => {
            const error = item.models[model].fde_km;
            return <td key={model}>{error === null ? '—' : number(error, 2) + ' km'}</td>;
          })}
        </tr>)}</tbody></table></div>
      <ul>{prescribed.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>}
    {!loading && issuedSic && <section className="panel report">
      <header><h2>Issue-time sea-ice benchmark</h2><span className="badge">NEAR-REAL-TIME VINTAGES</span></header>
      <p>NOAA/NSIDC G10016 v4, August–November 2026. Each forecast uses only files eligible at its issue time.
        The median age of the latest held-out input was {issuedSic.test_input_age_days.median} days.</p>
      <div className="table-scroll"><table><thead><tr><th>Lead</th><th>Issued forecasts</th><th>MAE</th>
        <th>RMSE</th><th>80% coverage</th><th>95% coverage</th></tr></thead><tbody>
        {Object.entries(issuedSic.sic_by_lead_hours).map(([lead, item]) => <tr key={lead}>
          <td>{lead} h</td><td>{item.test_issued_forecast_count}</td><td>{pct(item.mae)}</td>
          <td>{pct(item.rmse)}</td><td>{pct(item.interval_80.coverage)}</td><td>{pct(item.interval_95.coverage)}</td>
        </tr>)}</tbody></table></div>
      <ul>{issuedSic.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>}
    {!loading && issuedRoutes && <section className="panel report">
      <header><h2>Historical sea-ice route replay</h2><span className="badge">SEA ICE ONLY</span></header>
      <p>{issuedRoutes.held_out_issues} held-out issue dates. Routes use the issue-time SIC forecast and are scored
        against later observed SIC on their original schedules.</p>
      {issuedRoutes.sic_age_exclusion_hours && <p>
        The evidence policy excludes SIC inputs older than {issuedRoutes.sic_age_exclusion_hours} hours.
      </p>}
      <div className="table-scroll"><table><thead><tr><th>Corridor</th><th>Objective</th><th>Planned</th>
        <th>Verified SIC</th><th>Mean SIC exposure index-hours</th></tr></thead><tbody>
        {Object.entries(issuedRoutes.summary).flatMap(([key, item]) =>
          (['fast', 'safer'] as const).map((policy) => <tr key={key + policy}>
            <td>{key.replaceAll('-', ' ')}</td><td>{policy === 'fast' ? 'Fastest' : 'Lower SIC exposure'}</td>
            <td>{item[policy].planned} / {item[policy].issued_with_available_sic}</td>
            <td>{item[policy].verified_sic_exposure}</td>
            <td>{number(item[policy].mean_realized_sic_exposure_index_hours, 3)}</td>
          </tr>))}</tbody></table></div>
      <ul>{issuedRoutes.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>}
    {!loading && synthetic && <section className="panel report">
      <header><h2>Controlled route ablations</h2><span className="badge amber">SYNTHETIC FIXTURE</span></header>
      <p>Each variant uses the same {synthetic.held_out_issue_blocks
        ? synthetic.held_out_issue_blocks[1] - synthetic.held_out_issue_blocks[0] + 1 : 24} held-out simulated realizations.</p>
      <div className="table-scroll"><table><thead><tr><th>Variant</th><th>Pairing</th><th>Mean exposure</th>
        <th>Tail exposure</th><th>Energy score</th><th>Unsupported decision with withheld SIC</th></tr></thead><tbody>
        {Object.entries(synthetic.variants).map(([variant, item]) => <tr key={variant}>
          <td>{variant}</td><td>{item.pairing}</td><td>{number(item.mean_realized_exposure, 2)}</td>
          <td>{number(item.realized_tail_exposure, 2)}</td><td>{number(item.multivariate?.energy_score, 3)}</td>
          <td>{item.would_recommend_unsupported_route_under_policy ? 'Yes' : 'No'}</td>
        </tr>)}</tbody></table></div>
      <p>B2 minus B1 mean exposure: {number(synthetic.paired_route_exposure.B2_minus_B1_mean, 3)}.
        {' '}95% paired bootstrap interval [{synthetic.paired_route_exposure.bootstrap_95_interval.map((v) => number(v, 3)).join(', ')}].</p>
      {synthetic.ensemble_coverage && <>
        <h3>Held-out ensemble coverage</h3>
        <div className="table-scroll"><table><thead><tr><th>Lead</th><th>Nominal level</th><th>SIC coverage</th>
          <th>Iceberg coverage</th><th>Iceberg radius</th></tr></thead><tbody>
          {Object.entries(synthetic.ensemble_coverage).flatMap(([lead, levels]) => Object.entries(levels).map(([level, item]) =>
            <tr key={lead + level}><td>{lead} h</td><td>{level}%</td><td>{pct(item.sic.coverage)}</td>
              <td>{pct(item.iceberg.test_coverage)}</td><td>{number(item.iceberg.radius_km)} km</td></tr>
          ))}</tbody></table></div>
      </>}
      {synthetic.exploratory_voi && <>
        <h3>Exploratory observation selection</h3>
        <div className="table-scroll"><table><thead><tr><th>Policy</th><th>Requests</th><th>Mean regret</th></tr></thead><tbody>
          {Object.entries(synthetic.exploratory_voi).map(([policy, item]) =>
            <tr key={policy}><td>{policy.replace('_', ' ')}</td><td>{item.observations}</td>
              <td>{number(item.mean_regret, 3)}</td></tr>
          )}</tbody></table></div>
      </>}
      <ul>{synthetic.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>}
    {!loading && benchmarks && <section className="panel report">
      <header><h2>Route sensitivity and exact benchmark</h2><span className="badge amber">SYNTHETIC FIXTURE</span></header>
      <h3>Scenario coupling</h3>
      <div className="table-scroll"><table><thead><tr><th>Members</th><th>Departure lead</th><th>Same route</th>
        <th>B2 minus B1 realized exposure</th><th>Tail change on the B1 path</th></tr></thead><tbody>
        {benchmarks.coupling.map((item) => <tr key={item.departure_lead_hours}>
          <td>{item.members}</td><td>{item.departure_lead_hours} h</td>
          <td>{item.paired ? (item.paired.same_selected_geometry ? 'Yes' : 'No') : '—'}</td>
          <td>{number(item.paired?.B2_minus_B1_mean_realized_exposure, 3)}</td>
          <td>{number(item.paired?.coupling_tail_delta_on_B1_path, 3)}</td>
        </tr>)}</tbody></table></div>
      <h3>Observation quality</h3>
      <div className="table-scroll"><table><thead><tr><th>Policy</th><th>Unsupported routes</th><th>Abstentions</th></tr></thead><tbody>
        {Object.entries(benchmarks.evidence.policy_comparison).map(([name, policy]) => <tr key={name}>
          <td>{name.replaceAll('_', ' ')}</td><td>{pct(policy.false_reassurance_rate)}</td><td>{pct(policy.abstention_rate)}</td>
        </tr>)}</tbody></table></div>
      <p>The optimizer was compared against {benchmarks.exact_optimizer.feasible_terminal_paths} feasible timed paths on a
        small artificial grid. Relative objective gaps {Object.entries(benchmarks.exact_optimizer.objectives)
          .map(([name, score]) => `${name} ${pct(score.relative_gap)}`).join(', ')}.</p>
    </section>}
    {!loading && !error && !historical && !synthetic && !prescribed && !issuedSic && !issuedRoutes && !benchmarks &&
      <p>Evaluation reports are unavailable.</p>}
  </main>;
}
