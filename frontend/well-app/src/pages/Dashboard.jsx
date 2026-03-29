// src/pages/Dashboard.jsx
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, LineChart, Line } from 'recharts';
import { getStats } from '../utils/api';
import { MetricCard, DryBadge, WQBadge, Loading, SectionCard } from '../components/Shared';
import { format } from 'date-fns';

const COLORS = ['#f85149','#d29922','#3fb950'];

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const nav = useNavigate();

  useEffect(() => {
    getStats().then(s => { setStats(s); setLoading(false); })
              .catch(() => setLoading(false));
  }, []);

  if (loading) return <div className="gpad"><Loading text="Loading dashboard..." /></div>;

  if (!stats || stats.total_predictions === 0) return (
    <div className="gpad" style={{ display:'flex', flexDirection:'column', gap:16 }}>
      <div>
        <div className="page-title">Dashboard</div>
        <div className="page-sub">No predictions yet — run your first prediction</div>
      </div>
      <div style={{ background:'var(--bg2)', border:'1px solid var(--border)', borderRadius:'var(--r)', padding:'40px', textAlign:'center' }}>
        <div style={{ fontSize:40, marginBottom:12 }}>🌊</div>
        <div style={{ fontFamily:'var(--mono)', color:'var(--text2)', fontSize:13 }}>No well assessments recorded yet</div>
        <button className="btn btn-primary" style={{ marginTop:16 }} onClick={() => nav('/predict')}>
          Run First Prediction
        </button>
      </div>
    </div>
  );

  const pieData = [
    { name:'Poor',     value: stats.water_quality.poor },
    { name:'Marginal', value: stats.water_quality.marginal },
    { name:'Good',     value: stats.water_quality.good },
  ].filter(d => d.value > 0);

  const dryData = [
    { name:'Successful', value: stats.successful_wells, fill:'#3fb950' },
    { name:'Dry Well',   value: stats.dry_wells,        fill:'#f85149' },
  ];

  return (
    <div style={{ display:'flex', flexDirection:'column', gap:0 }}>
      <div className="page-header">
        <div className="page-title">Dashboard</div>
        <div className="page-sub">Real-time overview of well suitability assessments</div>
      </div>

      <div className="gpad" style={{ display:'flex', flexDirection:'column', gap:16 }}>
        {/* Metrics */}
        <div className="g4">
          <MetricCard label="Total Assessments" value={stats.total_predictions} sub="All-time" />
          <MetricCard label="Successful Wells"  value={stats.successful_wells}
            sub={`${Math.round(stats.successful_wells/Math.max(stats.total_predictions,1)*100)}% success rate`}
            color="var(--green)" />
          <MetricCard label="Dry Wells"         value={stats.dry_wells}
            sub="High risk sites" color="var(--red)" />
          <MetricCard label="Avg Drill Depth"   value={`${stats.avg_drill_depth_m}m`}
            sub={`${stats.avg_discharge_lps} lps avg yield`} />
        </div>

        <div className="g2">
          {/* Dry vs Success chart */}
          <SectionCard title="Well Classification Split" color="var(--green)">
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={dryData} margin={{top:5,right:10,left:-20,bottom:5}}>
                <XAxis dataKey="name" tick={{fontSize:11,fill:'var(--text2)',fontFamily:'var(--mono)'}} axisLine={false} tickLine={false} />
                <YAxis tick={{fontSize:11,fill:'var(--text2)',fontFamily:'var(--mono)'}} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{background:'var(--bg2)',border:'1px solid var(--border)',borderRadius:6,fontSize:12,fontFamily:'var(--mono)'}} />
                <Bar dataKey="value" radius={[4,4,0,0]}>
                  {dryData.map((d,i) => <Cell key={i} fill={d.fill} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </SectionCard>

          {/* Water quality pie */}
          <SectionCard title="Water Quality Distribution" color="var(--blue)">
            <div style={{ display:'flex', alignItems:'center', gap:16 }}>
              <ResponsiveContainer width={160} height={160}>
                <PieChart>
                  <Pie data={pieData} cx={75} cy={75} innerRadius={45} outerRadius={70}
                    dataKey="value" paddingAngle={2}>
                    {pieData.map((e,i) => <Cell key={i} fill={COLORS[i]} />)}
                  </Pie>
                  <Tooltip contentStyle={{background:'var(--bg2)',border:'1px solid var(--border)',borderRadius:6,fontSize:12}} />
                </PieChart>
              </ResponsiveContainer>
              <div style={{ display:'flex', flexDirection:'column', gap:8 }}>
                {pieData.map((d,i) => (
                  <div key={i} style={{ display:'flex', alignItems:'center', gap:8, fontSize:12 }}>
                    <div style={{ width:8,height:8,borderRadius:'50%',background:COLORS[i],flexShrink:0 }} />
                    <span style={{ color:'var(--text2)',fontFamily:'var(--mono)' }}>{d.name}</span>
                    <span style={{ color:'var(--text)',fontWeight:600,fontFamily:'var(--mono)',marginLeft:'auto' }}>{d.value}</span>
                  </div>
                ))}
              </div>
            </div>
          </SectionCard>
        </div>

        {/* Recent predictions */}
        <SectionCard title="Recent Assessments" color="var(--purple)"
          action={<button className="btn btn-secondary btn-sm" onClick={() => nav('/history')}>View All</button>}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Location</th><th>Date</th><th>Classification</th>
                <th>Water Quality</th><th>Depth (m)</th><th>Yield (lps)</th>
              </tr>
            </thead>
            <tbody>
              {(stats.recent||[]).map(r => (
                <tr key={r.id} onClick={() => nav(`/history/${r.id}`)}>
                  <td style={{ maxWidth:160, overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap', fontFamily:'var(--mono)', fontSize:11 }}>
                    {r.location_name || `${Number(r.latitude).toFixed(3)}, ${Number(r.longitude).toFixed(3)}`}
                  </td>
                  <td style={{ fontFamily:'var(--mono)', fontSize:11, color:'var(--text2)' }}>
                    {r.created_at ? format(new Date(r.created_at), 'dd MMM, HH:mm') : '—'}
                  </td>
                  <td><DryBadge label={r.dry_label} /></td>
                  <td><WQBadge wq={r.water_quality} /></td>
                  <td style={{ fontFamily:'var(--mono)' }}>{Number(r.drill_depth).toFixed(0)}</td>
                  <td style={{ fontFamily:'var(--mono)' }}>{Number(r.discharge).toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </SectionCard>

        {/* Model performance reminder */}
        <div style={{ background:'var(--blue-d)', border:'1px solid rgba(88,166,255,0.2)', borderRadius:'var(--rs)', padding:'12px 16px', display:'flex', alignItems:'center', gap:12 }}>
          <div style={{ width:6,height:6,borderRadius:'50%',background:'var(--blue)',flexShrink:0 }} />
          <div style={{ fontSize:12, fontFamily:'var(--mono)', color:'var(--text2)' }}>
            Model performance from your training — Dry well: <b style={{color:'var(--text)'}}>acc=0.983</b> · Water quality: <b style={{color:'var(--text)'}}>acc=0.999</b> · Depth R²: <b style={{color:'var(--text)'}}>0.981</b>
          </div>
        </div>
      </div>
    </div>
  );
}