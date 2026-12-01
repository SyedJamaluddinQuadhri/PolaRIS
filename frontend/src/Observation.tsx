import {useEffect, useState} from 'react';
import {api, number} from './types';

interface Candidate {
  id: string; observation: string; lead_hours: number; simulated_cost: number; gross_voi: number;
  net_voi: number; feasible: boolean; recommended: boolean; distinct_post_observation_actions: number;
}

export function Observation({request}: {request: object}) {
  const [revision, setRevision] = useState(0);
  const [rows, setRows] = useState<Candidate[]>();
  const [error, setError] = useState('');
  const body = JSON.stringify(request);
  useEffect(() => {
    if (!revision) return;
    const controller = new AbortController();
    api<{candidates: Candidate[]}>('/observations/value', JSON.parse(body), controller.signal).then((result) => {
      if (!Array.isArray(result.candidates)) throw new Error('Unexpected observation evaluation response.');
      if (!controller.signal.aborted) setRows(result.candidates);
    }).catch((err: Error) => {if (!controller.signal.aborted) setError(err.message);});
    return () => controller.abort();
  }, [body, revision]);
  return <section className="panel report" aria-label="Observation evaluation">
    <header><h2>Pre-departure observation value</h2><span className="badge amber">SYNTHETIC ESTIMATES</span></header>
    <p>Score hypothetical observations for these route inputs. Delivery timing and realized costs are available in Voyage replay.</p>
    <button className="reset voyage-action" disabled={revision > 0 && !rows && !error}
      onClick={() => {setRows(undefined); setError(''); setRevision((n) => n + 1);}}>Evaluate observations</button>
    {error && <p className="error" role="alert">{error}</p>}
    {revision > 0 && !error && !rows && <p role="status">Scoring observation candidates…</p>}
    {rows && <>
      <p role="status">{rows.some((row) => row.recommended) ? 'The model identifies a positive-net hypothetical observation.'
        : 'No observation is recommended for this plan.'}</p>
      <div className="table-scroll"><table><thead><tr><th>Observation</th><th>Lead</th><th>Gross value</th><th>Cost</th><th>Net value</th><th>Decision</th></tr></thead>
        <tbody>{rows.map((row) => <tr key={row.id}><td>{row.observation.replaceAll('_', ' ')}</td>
          <td>{row.lead_hours} h</td><td>{number(row.gross_voi, 3)}</td><td>{number(row.simulated_cost, 3)}</td>
          <td>{number(row.net_voi, 3)}</td><td>{!row.feasible ? 'Unavailable' : row.recommended ? 'Recommended'
            : row.distinct_post_observation_actions < 2 ? 'Same action after either signal' : 'Skipped'}</td></tr>)}</tbody>
      </table></div>
    </>}
  </section>;
}
