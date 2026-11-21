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
interface Synthetic {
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
const pct = (value: number | null) => value === null ? '—' : number(value * 100, 1) + '%';

export function Research() {
  const [historical, setHistorical] = useState<Historical | null>(null);
  const [trained, setTrained] = useState<Trained | null>(null);
  const [synthetic, setSynthetic] = useState<Synthetic | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      api<ModelReport<Historical>>('/model/historical-baselines', undefined, controller.signal),
      api<ModelReport<Synthetic>>('/model/synthetic-ablations', undefined, controller.signal),
      api<ModelReport<Trained>>('/model/historical-temporal-cnn', undefined, controller.signal),
    ]).then(([h, s, t]) => {
      setHistorical(h.report); setSynthetic(s.report); setTrained(t.report); setLoading(false);
    }).catch((reason: Error) => {
      if (!controller.signal.aborted) { setError(reason.message); setLoading(false); }
    });
    return () => controller.abort();
  }, []);

  return <main className="research">
    <div className="research-heading"><h1>Research validation</h1>
      <p>Held-out forecast errors and controlled uncertainty experiments for SIH26059.</p></div>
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
    {!loading && synthetic && <section className="panel report">
      <header><h2>Controlled route ablations</h2><span className="badge amber">SYNTHETIC FIXTURE</span></header>
      <p>Each variant is evaluated against the same 24 held-out simulated realizations.</p>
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
    {!loading && !error && !historical && !synthetic && <p>Evaluation reports are unavailable.</p>}
  </main>;
}
