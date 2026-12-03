import {useEffect, useRef, useState} from 'react';
import {COLORS, type Cell, type CellId, type Environment, type Field, type Icebergs,
  type Position, type Route, type RouteMode} from './types';

interface Props {
  env: Environment | null; icebergs: Icebergs | null; routes: Partial<Record<RouteMode, Route>>;
  selected: RouteMode; prior: Route | null; updated: Route | null; field: Field;
  showIcebergs: boolean; opacity: number; hour: number; start: CellId; goal: CellId; selectedCell: Cell | null;
  onCell: (cell: Cell) => void; picking: boolean;
}

const palette = ['#112a3b', '#154452', '#1a656b', '#25837f', '#56a7a0', '#a1cbc2', '#e5f1e4'];
const labels: Record<Field, string> = {
  forecast: 'Forecast SIC', observed: 'Observed SIC', hazard: 'Threshold frequency',
  quality: 'Evidence class', age: 'Observation age', spread: 'SIC member standard deviation',
};

function cellColor(cell: Cell, field: Field): string {
  if (cell.land) return '#233242';
  if (field === 'quality' && cell.quality === 'INSUFFICIENT_EVIDENCE') return '#372d49';
  if (field === 'quality') return cell.quality === 'LOW_CONFIDENCE' ? '#6a5634' : '#206868';
  if (field === 'age') return cell.sic_age_hours === null ? '#372d49' : cell.sic_age_hours > 24 ? '#745639' : '#267181';
  if (field === 'hazard') {
    if (cell.hazard_frequency === null) return '#372d49';
    return cell.hazard_frequency ? `rgba(225,116,66,${.4 + cell.hazard_frequency * .6})` : '#174452';
  }
  const value = field === 'spread' ? cell.sic_spread : field === 'observed' ? cell.observed_sic : cell.forecast_sic;
  if (value === null) return '#372d49';
  return palette[Math.min(palette.length - 1, Math.floor(value * palette.length))];
}

export function PolarMap(props: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const hit = useRef<(x: number, y: number) => Cell | undefined>(() => undefined);
  const [pan, setPan] = useState([0, 0]);
  const [cursor, setCursor] = useState<CellId>([7, 2]);
  const [zoom, setZoom] = useState(1);
  const [size, setSize] = useState({width: 0, height: 0});

  useEffect(() => {
    const node = canvas.current;
    if (!node) return;
    const observer = new ResizeObserver(([entry]) => setSize({
      width: entry.contentRect.width, height: entry.contentRect.height,
    }));
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const node = canvas.current;
    const {width, height} = size;
    if (!node || !width || !height) return;
    const scale = Math.min(window.devicePixelRatio || 1, 2);
    node.width = width * scale;
    node.height = height * scale;
    const ctx = node.getContext('2d');
    if (!ctx) return;
    ctx.scale(scale, scale);
    ctx.fillStyle = '#0c1928';
    ctx.fillRect(0, 0, width, height);
    if (!props.env) {hit.current = () => undefined; return;}

    const {x_m, y_m, cells} = props.env;
    const step = x_m[1] - x_m[0];
    const gridWidth = x_m.length, gridHeight = y_m.length;
    const tile = Math.min((width - 58) / gridWidth, (height - 70) / gridHeight) * zoom;
    const left = (width - gridWidth * tile) / 2 + pan[0], top = (height - gridHeight * tile) / 2 + pan[1];
    const plot = (x: number, y: number): Position => [
      left + ((x - x_m[0]) / step + .5) * tile,
      top + ((y_m[gridHeight - 1] - y) / step + .5) * tile,
    ];
    hit.current = (x, y) => {
      const column = Math.floor((x - left) / tile);
      const row = gridHeight - 1 - Math.floor((y - top) / tile);
      return cells.find((cell) => cell.row === row && cell.column === column);
    };

    const bg = ctx.createRadialGradient(width * .5, height * .45, 0, width * .5, height * .5, width * .68);
    bg.addColorStop(0, '#122438');
    bg.addColorStop(1, '#0a1523');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, width, height);
    ctx.save();
    ctx.beginPath();
    ctx.rect(left, top, gridWidth * tile, gridHeight * tile);
    ctx.clip();

    for (const cell of cells) {
      const [x, y] = plot(x_m[cell.column], y_m[cell.row]);
      ctx.globalAlpha = props.opacity;
      ctx.fillStyle = cellColor(cell, props.field);
      ctx.fillRect(x - tile / 2, y - tile / 2, tile + .35, tile + .35);
      ctx.globalAlpha = 1;
      ctx.strokeStyle = 'rgba(10, 23, 38, .25)';
      ctx.lineWidth = .65;
      ctx.strokeRect(x - tile / 2, y - tile / 2, tile, tile);
      if (cell.restricted || (!cell.land && cell.quality === 'INSUFFICIENT_EVIDENCE')) {
        ctx.save();
        ctx.beginPath();
        ctx.rect(x - tile / 2, y - tile / 2, tile, tile);
        ctx.clip();
        ctx.strokeStyle = cell.restricted ? '#c79667' : '#b491df';
        ctx.lineWidth = .65;
        for (let offset = -tile; offset <= tile; offset += 5) {
          ctx.beginPath();
          ctx.moveTo(x + offset, y - tile / 2);
          ctx.lineTo(x + offset - tile, y + tile / 2);
          ctx.stroke();
        }
        ctx.restore();
      }
    }

    ctx.strokeStyle = '#c0e3e729';
    ctx.lineWidth = 1;
    for (let i = 0; i <= gridWidth; i += 4) {
      ctx.beginPath(); ctx.moveTo(left + i * tile, top); ctx.lineTo(left + i * tile, top + gridHeight * tile);
      ctx.stroke();
    }
    for (let i = 0; i <= gridHeight; i += 4) {
      ctx.beginPath(); ctx.moveTo(left, top + i * tile); ctx.lineTo(left + gridWidth * tile, top + i * tile);
      ctx.stroke();
    }
    ctx.fillStyle = '#c6dae380';
    ctx.font = '600 10px system-ui, sans-serif';
    if (width > 480) {
      const [x, y] = plot(x_m[13], y_m[12]);
      ctx.fillText('W E D D E L L   S E A', x, y);
    }

    function drawPath(path: Position[], color: string, weight: number, dash: number[] = []) {
      if (!ctx || path.length < 2) return;
      ctx.beginPath();
      ctx.setLineDash(dash);
      for (const [index, position] of path.entries()) {
        const [x, y] = plot(...position);
        if (index === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.lineWidth = weight;
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      ctx.strokeStyle = color;
      ctx.stroke();
      ctx.setLineDash([]);
    }

    if (props.showIcebergs && props.icebergs) {
      const tracks = Object.values(props.icebergs.tracks_m);
      for (const track of tracks) drawPath(track, '#f4b97325', 1.25);
      const positions = Object.values(props.icebergs.selected_positions_m);
      const center = positions.reduce(([x, y], p) => [x + p[0], y + p[1]], [0, 0])
        .map((sum) => sum / positions.length) as Position;
      for (const p of positions) {
        const [x, y] = plot(...p);
        ctx.fillStyle = '#ffd7a877';
        ctx.beginPath(); ctx.arc(x, y, 2, 0, 2 * Math.PI); ctx.fill();
      }
      const [x, y] = plot(...center);
      const distances = positions.map((p) => Math.hypot(p[0] - center[0], p[1] - center[1])).sort((a, b) => a - b);
      const radius = distances[Math.ceil(.8 * distances.length) - 1] / step * tile;
      const marker = Math.max(5, radius);
      ctx.beginPath(); ctx.arc(x, y, marker, 0, 2 * Math.PI);
      ctx.fillStyle = '#ffd18915'; ctx.fill();
      ctx.strokeStyle = '#ffd189'; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.fillStyle = '#ffcc88'; ctx.font = '700 10px system-ui, sans-serif'; ctx.fillText('SIM-01', x + 10, y - 9);
    }

    const drawRoute = (route: Route, color: string, weight: number, dash: number[] = []) =>
      drawPath(route.path.map((point) => [point.x_m, point.y_m]), color, weight, dash);

    if (props.prior) drawRoute(props.prior, '#c2c9d5a0', 2.5, [4, 5]);
    else {
      for (const [mode, route] of Object.entries(props.routes)) {
        if (route && mode !== props.selected) drawRoute(route, COLORS[mode as RouteMode] + '82', 1.8, [3, 4]);
      }
    }
    const active = props.prior ? props.updated : props.routes[props.selected];
    if (active) {
      drawRoute(active, '#091723d4', 7);
      drawRoute(active, COLORS[props.selected], 3.5);
      const node = [...active.path].reverse().find((point) => point.arrival_hours <= props.hour);
      if (node && props.hour >= active.path[0].arrival_hours) {
        const [x, y] = plot(node.x_m, node.y_m);
        ctx.fillStyle = COLORS[props.selected];
        ctx.beginPath(); ctx.arc(x, y, 4, 0, 2 * Math.PI); ctx.fill();
      }
    }

    for (const [point, text] of [[props.start, 'A'], [props.goal, 'B']] as const) {
      const [x, y] = plot(x_m[point[1]], y_m[point[0]]);
      ctx.beginPath(); ctx.arc(x, y, 9, 0, 2 * Math.PI);
      ctx.fillStyle = '#0c1928'; ctx.fill();
      ctx.strokeStyle = '#ddf5f2'; ctx.lineWidth = 1.2; ctx.stroke();
      ctx.fillStyle = '#e9faf7'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.font = '700 10px system-ui, sans-serif'; ctx.fillText(text, x, y);
    }
    const highlight = props.picking ? cursor : props.selectedCell && [props.selectedCell.row, props.selectedCell.column];
    if (highlight) {
      const [x, y] = plot(x_m[highlight[1]], y_m[highlight[0]]);
      ctx.strokeStyle = '#fff';
      ctx.lineWidth = 2;
      ctx.strokeRect(x - tile / 2 + 1, y - tile / 2 + 1, tile - 2, tile - 2);
    }
    ctx.restore();
    const ruler = tile * 4;
    ctx.strokeStyle = '#c2d7de';
    ctx.lineWidth = 1;
    const rulerX = Math.max(13, left), rulerY = Math.min(height - 16, top + gridHeight * tile + 18);
    ctx.beginPath();
    ctx.moveTo(rulerX, rulerY - 3); ctx.lineTo(rulerX, rulerY);
    ctx.lineTo(rulerX + ruler, rulerY); ctx.lineTo(rulerX + ruler, rulerY - 3);
    ctx.stroke();
    ctx.fillStyle = '#b1c5d1'; ctx.font = '10px system-ui, sans-serif';
    ctx.textAlign = 'left'; ctx.textBaseline = 'bottom'; ctx.fillText('100 km', rulerX, rulerY - 4);
  }, [props, size, zoom, pan, cursor]);

  return <div className="map">
    <canvas ref={canvas} tabIndex={0} aria-describedby="map-keyboard" onKeyDown={(event) => {
      if (!props.env) return;
      const offsets: Record<string, CellId> = {ArrowUp: [1, 0], ArrowDown: [-1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1]};
      const offset = offsets[event.key];
      if (!offset && event.key !== 'Enter') return;
      event.preventDefault();
      const [row, column] = cursor;
      if (offset) {
        const next: CellId = [Math.min(props.env.y_m.length - 1, Math.max(0, row + offset[0])),
          Math.min(props.env.x_m.length - 1, Math.max(0, column + offset[1]))];
        setCursor(next);
        const cell = props.env.cells.find((item) => item.row === next[0] && item.column === next[1]);
        if (cell && !props.picking) props.onCell(cell);
      } else {
        const cell = props.env.cells.find((item) => item.row === row && item.column === column);
        if (cell) props.onCell(cell);
      }
    }} aria-label="Polar-stereographic forecast grid with selected navigation routes"
      onClick={(event) => {
        const rect = event.currentTarget.getBoundingClientRect();
        const cell = hit.current(event.clientX - rect.left, event.clientY - rect.top);
        if (cell) {setCursor([cell.row, cell.column]); props.onCell(cell);}
      }} style={{cursor: props.picking ? 'crosshair' : 'default'}} />
    <span id="map-keyboard" className="sr-only">Use arrow keys to move the grid cursor and Enter to select the cell.</span>
    <div className="map-tag"><span className="signal" /> {labels[props.field]} <span>· EPSG:3031</span></div>
    <div className="zoom">
      <button type="button" aria-label="Zoom in" onClick={() => setZoom(Math.min(2, zoom + .25))}>+</button>
      <button type="button" aria-label="Zoom out" onClick={() => setZoom(Math.max(.75, zoom - .25))}>−</button>
      <button type="button" aria-label="Reset map zoom" onClick={() => {setZoom(1); setPan([0, 0]);}}>⌂</button>
    </div>
    <div className="pan-controls" aria-label="Map pan controls">
      {([['left', -40, 0, '←'], ['right', 40, 0, '→'], ['up', 0, -40, '↑'], ['down', 0, 40, '↓']] as const)
        .map(([label, x, y, icon]) => <button key={label} aria-label={`Pan map ${label}`}
          onClick={() => setPan(([a, b]) => [Math.max(-240, Math.min(240, a + x)), Math.max(-190, Math.min(190, b + y))])}>{icon}</button>)}
    </div>
    <div className="map-legend">
      {props.field === 'forecast' || props.field === 'observed' || props.field === 'spread' ? <>
        <span>0%</span><i className="gradient" /><span>{props.field === 'spread' ? '100 pp SD' : '100% ice'}</span>
      </> : props.field === 'hazard' ? <>
        <span>0%</span><i className="gradient hazard-gradient" /><span>100% members</span>
      </> : props.field === 'quality' ? <>
        <span className="key assessed" /> Assessed <span className="key stale" /> Low confidence
        <span className="key missing" /> Insufficient
      </> : <><span className="key assessed" /> Recent <span className="key stale" /> Over 24 h</>}
      <span className="key missing" /> Unavailable
    </div>
  </div>;
}
