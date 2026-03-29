// src/pages/History.jsx
import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { getHistory, getPrediction, deletePrediction, generateReport } from '../utils/api';
import { useStore } from '../store';
import { DryBadge, WQBadge, Loading, SectionCard, VerdictBox, ModelComparison } from '../components/Shared';
import { format } from 'date-fns';
import { Trash2, FileText, ChevronLeft } from 'lucide-react';

export default function History() {
  const { id } = useParams();
  return id ? <HistoryDetail id={id} /> : <HistoryList />;
}

function HistoryList() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const { selectedIds, toggleSelected, clearSelected, addToast } = useStore();
  const [repTitle, setRepTitle] = useState('');
  const [repLoading, setRepLoading] = useState(false);
  const nav = useNavigate();

  const load = () => {
    setLoading(true);
    getHistory().then(d => { setData(d); setLoading(false); }).catch(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const handleDelete = async (e, id) => {
    e.stopPropagation();
    await deletePrediction(id);
    addToast('Deleted', 'info');
    load();
  };

  const handleReport = async () => {
    if (selectedIds.size === 0) { addToast('Select at least one record', 'error'); return; }
    setRepLoading(true);
    try {
      const r = await generateReport(repTitle || 'Well Assessment Report', [...selectedIds]);
      addToast(`Report generated: ${r.report_id}`, 'success');
      clearSelected();
      nav('/reports');
    } catch { addToast('Report generation failed', 'error'); }
    finally { setRepLoading(false); }
  };

  if (loading) return <div className="gpad"><Loading /></div>;

  return (
    <div style={{ display:'flex', flexDirection:'column' }}>
      <div className="page-header">
        <div style={{display:'flex',alignItems:'center',justifyContent:'space-between',paddingBottom:14}}>
          <div>
            <div className="page-title">Assessment History</div>
            <div className="page-sub">{data?.total || 0} records stored in SQLite · click row to view detail</div>
          </div>
          {selectedIds.size > 0 && (
            <div style={{display:'flex',gap:8,alignItems:'center'}}>
              <input className="field" style={{padding:'6px 10px',fontFamily:'var(--mono)',fontSize:12,background:'var(--bg)',border:'1px solid var(--border2)',borderRadius:'var(--rs)',color:'var(--text)',width:200}}
                placeholder="Report title..." value={repTitle} onChange={e => setRepTitle(e.target.value)} />
              <button className="btn btn-primary btn-sm" onClick={handleReport} disabled={repLoading}>
                <FileText size={13}/> Generate Report ({selectedIds.size})
              </button>
              <button className="btn btn-secondary btn-sm" onClick={clearSelected}>Clear</button>
            </div>
          )}
        </div>
      </div>

      <div className="gpad">
        {(!data?.items?.length) ? (
          <div style={{textAlign:'center',padding:40,color:'var(--text2)',fontFamily:'var(--mono)',fontSize:13}}>
            No predictions yet — go to Predict tab
          </div>
        ) : (
          <div className="card">
            <table className="data-table">
              <thead>
                <tr>
                  <th style={{width:32}}>☐</th>
                  <th>Location</th><th>Date</th><th>Classification</th>
                  <th>Water Quality</th><th>SWL (m)</th>
                  <th>Depth (m)</th><th>Yield</th><th>Risk</th><th></th>
                </tr>
              </thead>
              <tbody>
                {data.items.map(r => (
                  <tr key={r.id} onClick={() => nav(`/history/${r.id}`)}>
                    <td onClick={e => { e.stopPropagation(); toggleSelected(r.id); }}>
                      <input type="checkbox" checked={selectedIds.has(r.id)} readOnly
                        style={{accentColor:'var(--blue)',cursor:'pointer'}} />
                    </td>
                    <td style={{maxWidth:160,overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap',fontFamily:'var(--mono)',fontSize:11}}>
                      {r.location_name || `${Number(r.latitude).toFixed(3)}, ${Number(r.longitude).toFixed(3)}`}
                    </td>
                    <td style={{fontFamily:'var(--mono)',fontSize:11,color:'var(--text2)'}}>
                      {r.created_at ? format(new Date(r.created_at), 'dd MMM yy') : '—'}
                    </td>
                    <td><DryBadge label={r.dry_label} /></td>
                    <td><WQBadge wq={r.water_quality} /></td>
                    <td style={{fontFamily:'var(--mono)'}}>{Number(r.swl).toFixed(1)}</td>
                    <td style={{fontFamily:'var(--mono)'}}>{Number(r.drill_depth).toFixed(0)}</td>
                    <td style={{fontFamily:'var(--mono)'}}>{Number(r.discharge).toFixed(2)}</td>
                    <td>
                      <div style={{display:'flex',alignItems:'center',gap:4}}>
                        <div style={{width:40,height:5,background:'rgba(255,255,255,0.06)',borderRadius:3,overflow:'hidden'}}>
                          <div style={{height:'100%',width:`${Math.round((r.risk_score||0)/13*100)}%`,background:r.dry_label==='DRY WELL'?'var(--red)':'var(--green)',borderRadius:3}} />
                        </div>
                        <span style={{fontFamily:'var(--mono)',fontSize:10,color:'var(--text2)'}}>{r.risk_score}</span>
                      </div>
                    </td>
                    <td onClick={e => handleDelete(e, r.id)}>
                      <button className="btn btn-danger btn-sm" style={{padding:'3px 7px'}}>
                        <Trash2 size={12} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

function HistoryDetail({ id }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const nav = useNavigate();

  useEffect(() => {
    getPrediction(id).then(d => { setData(d); setLoading(false); });
  }, [id]);

  if (loading) return <div className="gpad"><Loading /></div>;
  if (!data) return <div className="gpad">Not found</div>;

  const res = data.all_results?.prediction || data.all_results;
  const rec = data.all_results?.recommendation;
  const wdata = data.weather_data || {};

  return (
    <div style={{ display:'flex', flexDirection:'column' }}>
      <div className="page-header">
        <div style={{display:'flex',alignItems:'center',gap:12,paddingBottom:14}}>
          <button className="btn btn-secondary btn-sm" onClick={() => nav('/history')}>
            <ChevronLeft size={13} /> Back
          </button>
          <div>
            <div className="page-title">{data.location_name || 'Well Assessment'}</div>
            <div className="page-sub">{data.latitude?.toFixed(4)}, {data.longitude?.toFixed(4)} · {data.created_at ? format(new Date(data.created_at),'dd MMM yyyy, HH:mm') : ''}</div>
          </div>
        </div>
      </div>

      <div className="gpad" style={{display:'flex',flexDirection:'column',gap:14}}>
        {res && <VerdictBox result={res} />}

        <div className="g2">
          <SectionCard title="Key Inputs" color="var(--blue)">
            <table className="data-table">
              <tbody>
                {[['SWL',data.swl,'m'],['Rainfall',data.rainfall,'mm/yr'],['Elevation',data.elevation,'m'],
                  ['Slope',data.slope,'°'],['EC',data.ec,'µS/cm'],['Chloride',data.chloride,'mg/l'],
                  ['Fluoride',data.fluoride,'mg/l'],['Nitrate',data.nitrate,'mg/l']].map(([k,v,u])=>(
                  <tr key={k}>
                    <td style={{color:'var(--text2)',fontFamily:'var(--mono)',fontSize:11}}>{k}</td>
                    <td style={{fontFamily:'var(--mono)',textAlign:'right'}}>{Number(v).toFixed(2)} {u}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </SectionCard>

          <SectionCard title="Weather / API Data" color="var(--green)">
            <table className="data-table">
              <tbody>
                {Object.entries(wdata).filter(([k]) => !['source','error','days_sampled'].includes(k)).map(([k,v])=>(
                  <tr key={k}>
                    <td style={{color:'var(--text2)',fontFamily:'var(--mono)',fontSize:10,textTransform:'uppercase',letterSpacing:'0.4px'}}>{k.replace(/_/g,' ')}</td>
                    <td style={{fontFamily:'var(--mono)',textAlign:'right',fontSize:12}}>{typeof v==='number'?v.toFixed(2):String(v)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </SectionCard>
        </div>

        {rec && (
          <SectionCard title="Drilling Recommendation" color="var(--amber)">
            <div className="g2" style={{gap:10}}>
              {[['Aquifer',rec.aquifer_type],['Technique',rec.technique],['Casing',rec.casing],
                ['Target Zone',`${rec.target_zone_top}–${rec.target_zone_bot} m`]].map(([k,v])=>(
                <div key={k} style={{background:'var(--bg)',borderRadius:'var(--rs)',padding:'10px 12px'}}>
                  <div style={{fontFamily:'var(--mono)',color:'var(--text2)',fontSize:10,marginBottom:4}}>{k.toUpperCase()}</div>
                  <div style={{fontSize:12,fontWeight:500}}>{v}</div>
                </div>
              ))}
            </div>
            {rec.treatment?.length > 0 && (
              <div style={{marginTop:12}}>
                <div style={{fontSize:10,fontFamily:'var(--mono)',color:'var(--text2)',marginBottom:6}}>TREATMENT</div>
                {rec.treatment.map((t,i)=>(
                  <div key={i} style={{fontSize:12,padding:'5px 0',borderBottom:'1px solid var(--border)',color:'var(--text2)'}}>{t}</div>
                ))}
              </div>
            )}
          </SectionCard>
        )}

        {res?.model_comparison && (
          <SectionCard title="Model Comparison" color="var(--purple)">
            <ModelComparison comparison={res.model_comparison} />
          </SectionCard>
        )}

        {data.notes && (
          <SectionCard title="Field Notes" color="var(--text2)">
            <div style={{fontFamily:'var(--mono)',fontSize:12,color:'var(--text2)',lineHeight:1.7}}>{data.notes}</div>
          </SectionCard>
        )}
      </div>
    </div>
  );
}