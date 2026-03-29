// src/components/Sidebar.jsx
import { NavLink } from 'react-router-dom';
import { LayoutDashboard, MapPin, History, FileText, BarChart3, Settings } from 'lucide-react';
import { useStore } from '../store';

const navItems = [
  { to: '/',          icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/predict',   icon: MapPin,          label: 'Predict' },
  { to: '/history',   icon: History,         label: 'History' },
  { to: '/reports',   icon: FileText,        label: 'Reports' },
  { to: '/analytics', icon: BarChart3,       label: 'Analytics' },
];

export function Sidebar() {
  return (
    <div className="sidebar">
      <div className="sidebar-logo">
        <div className="logo-mark">W</div>
        <div className="logo-text">
          <div className="app-name">WellSuit</div>
          <div className="app-ver">v2.0 · ML + API</div>
        </div>
      </div>
      <nav className="sidebar-nav">
        <div className="nav-section-label">Main</div>
        {navItems.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to} to={to} end={to === '/'}
            className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
          >
            <Icon size={15} /> {label}
          </NavLink>
        ))}
      </nav>
      <div className="sidebar-footer">
        Well Suitability Model<br />
        Open-Meteo · Open-Elevation<br />
        SQLite · FastAPI
      </div>
    </div>
  );
}

// Toast notifications
export function ToastContainer() {
  const toasts = useStore(s => s.toasts);
  return (
    <div className="toast-wrap">
      {toasts.map(t => (
        <div key={t.id} className={`toast ${t.type}`}>{t.msg}</div>
      ))}
    </div>
  );
}

// Verdict box
export function VerdictBox({ result }) {
  if (!result) return null;
  const cls = result.dry_code === 0 ? 'verdict-dry'
    : result.risk_score >= 2 ? 'verdict-marginal' : 'verdict-success';
  const icon = result.dry_code === 0 ? '✗' : result.risk_score >= 2 ? '⚠' : '✓';
  const col  = result.dry_code === 0 ? 'var(--red)'
    : result.risk_score >= 2 ? 'var(--amber)' : 'var(--green)';
  const pct  = Math.round((result.risk_score || 0) / 13 * 100);
  return (
    <div className={`verdict-box ${cls}`}>
      <div style={{ fontSize:17, fontWeight:700, color:col, display:'flex', alignItems:'center', gap:8, marginBottom:8 }}>
        <span>{icon}</span> <span>{result.dry_label}</span>
        <span style={{ fontSize:11, fontFamily:'var(--mono)', color:'inherit', opacity:0.7, marginLeft:'auto' }}>
          {result.mode === 'ml' ? '★ ML MODEL' : '◈ RULE-BASED'}
        </span>
      </div>
      <div style={{ fontSize:12, fontFamily:'var(--mono)', color:'rgba(255,255,255,0.5)', marginBottom:8 }}>
        Risk score: <b style={{color:'var(--text)'}}>{result.risk_score}</b>/13 &nbsp;·&nbsp;
        P(success): <b style={{color:col}}>{((result.p_success||0)*100).toFixed(1)}%</b>
      </div>
      <div className="bar-track" style={{ height:5 }}>
        <div className="bar-fill" style={{ width:`${pct}%`, background:col, height:'100%' }} />
      </div>
      <div style={{ display:'flex', gap:6, flexWrap:'wrap', marginTop:10 }}>
        <WQBadge wq={result.water_quality} />
        <span className="badge badge-blue">Depth: {result.drill_depth_m}m</span>
        <span className="badge badge-blue">Yield: {result.discharge_lps} lps</span>
      </div>
    </div>
  );
}

export function WQBadge({ wq }) {
  const map = { 'Poor':'badge-red', 'Marginal':'badge-amber', 'Good':'badge-green' };
  return <span className={`badge ${map[wq]||'badge-blue'}`}>💧 {wq}</span>;
}

export function DryBadge({ label }) {
  return <span className={`badge ${label==='DRY WELL'?'badge-red':'badge-green'}`}>{label}</span>;
}

// Metric grid
export function MetricCard({ label, value, sub, color }) {
  return (
    <div className="metric">
      <div className="metric-label">{label}</div>
      <div className="metric-val" style={color?{color}:{}}>{value}</div>
      {sub && <div className="metric-sub">{sub}</div>}
    </div>
  );
}

// Loading overlay
export function Loading({ text='Loading...' }) {
  return (
    <div style={{ display:'flex', alignItems:'center', gap:10, padding:20, color:'var(--text2)', fontFamily:'var(--mono)', fontSize:13 }}>
      <div className="spinner" /> {text}
    </div>
  );
}

// Real-time chip
export function RTChip({ source }) {
  return (
    <span className="rt-chip">
      <span className="rt-dot" /> Live · {source||'API'}
    </span>
  );
}

// Section card
export function SectionCard({ title, color='var(--blue)', children, action }) {
  return (
    <div className="card">
      <div className="card-head">
        <div className="card-dot" style={{ background: color }} />
        {title}
        {action && <div style={{ marginLeft:'auto' }}>{action}</div>}
      </div>
      <div className="card-body">{children}</div>
    </div>
  );
}

// Model comparison table
export function ModelComparison({ comparison }) {
  if (!comparison) return null;
  return (
    <table className="data-table">
      <thead><tr><th>Task</th><th>Gradient Boosting</th><th>Random Forest</th><th>Ensemble</th></tr></thead>
      <tbody>
        <tr>
          <td style={{fontFamily:'var(--mono)',color:'var(--text2)'}}>Dry well</td>
          <td>{comparison.dry_well?.gradient_boosting?.pred} <span style={{color:'var(--text2)',fontSize:10}}>({((comparison.dry_well?.gradient_boosting?.p_success||0)*100).toFixed(1)}%)</span></td>
          <td>{comparison.dry_well?.random_forest?.pred} <span style={{color:'var(--text2)',fontSize:10}}>({((comparison.dry_well?.random_forest?.p_success||0)*100).toFixed(1)}%)</span></td>
          <td style={{color:'var(--text2)'}}>—</td>
        </tr>
        <tr>
          <td style={{fontFamily:'var(--mono)',color:'var(--text2)'}}>Water quality</td>
          <td>{comparison.water_quality?.gradient_boosting}</td>
          <td>{comparison.water_quality?.random_forest}</td>
          <td style={{color:'var(--text2)'}}>—</td>
        </tr>
        <tr>
          <td style={{fontFamily:'var(--mono)',color:'var(--text2)'}}>Drill depth (m)</td>
          <td>{comparison.drill_depth?.gradient_boosting}</td>
          <td>{comparison.drill_depth?.random_forest}</td>
          <td style={{color:'var(--blue)',fontWeight:600}}>{comparison.drill_depth?.ensemble}</td>
        </tr>
        <tr>
          <td style={{fontFamily:'var(--mono)',color:'var(--text2)'}}>Discharge (lps)</td>
          <td>{comparison.discharge?.gradient_boosting}</td>
          <td>{comparison.discharge?.random_forest}</td>
          <td style={{color:'var(--blue)',fontWeight:600}}>{comparison.discharge?.ensemble}</td>
        </tr>
      </tbody>
    </table>
  );
}