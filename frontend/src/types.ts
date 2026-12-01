export type Case = 'initial' | 'update' | 'withheld' | 'stale';
export type Method = 'coupled' | 'independent' | 'deterministic';
export type Vessel = 'research' | 'ice-capable';
export type CellId = [number, number];
export type RouteMode = 'fast' | 'safer' | 'fuel' | 'balanced';
export type Field = 'forecast' | 'observed' | 'hazard' | 'quality' | 'age' | 'spread';
export type Quality = 'OBSERVED_ASSESSED' | 'FORECAST_ASSESSED' | 'LOW_CONFIDENCE' | 'INSUFFICIENT_EVIDENCE';
export interface Cell {
  row: number; column: number; observed_sic: number | null; forecast_sic: number | null;
  hazard_frequency: number | null; sic_spread: number | null; quality: Quality;
  sic_age_hours: number | null; land: boolean; restricted: boolean;
}
export interface Environment {
  meta: { issue_time: string; valid_time: string; scenario_set_id: string; calibration: string; dataset_id: string; model_id: string; source_cutoff: string };
  x_m: number[]; y_m: number[]; cells: Cell[];
  vessels: {id: Vessel; label: string; speed_kmh: number; clearance_km: number; ice_limit: number}[];
}
export type Position = [number, number];
export interface Icebergs {
  tracks_m: Record<string, Position[]>;
  selected_positions_m: Record<string, Position>;
}
export interface Route {
  route_id: string; forecast_issue_time: string; path: {row: number; column: number; x_m: number; y_m: number; arrival_hours: number}[];
  eta_hours: number; distance_km: number; fuel_index: number; expected_exposure: number | null;
  tail_exposure: number | null; warnings: string[]; departs_at: string; arrives_at: string;
}
export interface Trace {
  scenario_event: string;
  triggered: boolean; decision: 'retain' | 'switch' | 'abstain'; reason: string;
  trigger_conditions: string[]; route: Route | null; expected_delta: number | null;
  tail_delta: number | null;
  counterfactuals: {held_component: string; would_switch: boolean; same_selected_geometry: boolean}[];
}
export interface ModelReport<T> {report: T | null; provenance: string; limitations: string[]}

export async function api<T>(path: string, body?: object, signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(20_000);
  const requestSignal = signal ? AbortSignal.any([signal, timeout]) : timeout;
  const base = (import.meta as ImportMeta & {env: {VITE_API_BASE_URL?: string}}).env.VITE_API_BASE_URL ?? '';
  try {
    const response = await fetch(base.replace(/\/$/, '') + path, body === undefined ? {signal: requestSignal} : {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), signal: requestSignal,
    });
    const json = response.headers.get('content-type')?.includes('application/json');
    if (!json) throw new Error(`Backend returned an unexpected response (HTTP ${response.status}).`);
    const result = await response.json();
    if (!response.ok) {
      throw new Error(typeof result?.detail === 'string' ? result.detail : `Check the selected inputs (HTTP ${response.status}).`);
    }
    return result as T;
  } catch (error) {
    if (timeout.aborted && !signal?.aborted) throw new Error('Backend request timed out. Try again.');
    if (error instanceof TypeError && !requestSignal.aborted) throw new Error('Backend is unreachable. Check the connection and try again.');
    throw error;
  }
}

export const modes: RouteMode[] = ['balanced', 'fast', 'safer', 'fuel'];
export const routeNames: Record<RouteMode, string> = {
  balanced: 'Balanced', fast: 'Fastest', safer: 'Lower exposure', fuel: 'Fuel-aware',
};
export const COLORS: Record<RouteMode, string> = {
  balanced: '#d2ffac', fast: '#77dafa', safer: '#bfacff', fuel: '#ffd698',
};
export const number = (value: number | null | undefined, digits = 1) =>
  value === null || value === undefined ? '—' : value.toLocaleString('en', {maximumFractionDigits: digits});
export const displayDate = (value?: string) => value
  ? new Intl.DateTimeFormat('en-GB', {
    timeZone: 'UTC', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
  }).format(new Date(value)) + ' UTC'
  : '—';
