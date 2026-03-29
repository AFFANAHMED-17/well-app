// src/pages/Reports.jsx
import { useEffect, useState } from 'react';
import { getReports, downloadReport } from '../utils/api';
import { Loading, SectionCard } from '../components/Shared';
import { format } from 'date-fns';
import { Download, FileText } from 'lucide-react';

export default function Reports() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getReports().then(r => { setReports(r); setLoading(false); }).catch(() => setLoading(false));
  }, []);

  if (loading) return <div className="gpad"><Loading /></div>;

  return (
    <div style={{ display:'flex', flexDirection:'column' }}>
      <div className="page-header">
        <div className="page-title">Reports</div>
        <div className="page-sub">Generated PDF/JSON reports — select wells from History to create new reports</div>
      </div>

      <div className="gpad" style={{ display:'flex', flexDirection:'column', gap:12 }}>
        {/* How to create */}
        <div style={{background:'var(--blue-d)',border:'1px solid rgba(88,166,255,0.2)',borderRadius:'var(--rs)',padding:'12px 16px',fontSize:12,fontFamily:'var(--mono)',color:'var(--text2)'}}>
          <b style={{color:'var(--text)'}}>How to create a report:</b> Go to History → check records → enter title → click "Generate Report"
        </div>

        {reports.length === 0 ? (
          <div style={{textAlign:'center',padding:40,color:'var(--text2)',fontFamily:'var(--mono)',fontSize:13,background:'var(--bg2)',border:'1px solid var(--border)',borderRadius:'var(--r)'}}>
            <FileText size={32} style={{marginBottom:12,opacity:0.3}} />
            <div>No reports yet</div>
          </div>
        ) : (
          <div style={{ display:'flex', flexDirection:'column', gap:8 }}>
            {reports.map(r => (
              <div key={r.id} style={{background:'var(--bg2)',border:'1px solid var(--border)',borderRadius:'var(--r)',padding:'14px 18px',display:'flex',alignItems:'center',gap:14}}>
                <FileText size={20} style={{color:'var(--blue)',flexShrink:0}} />
                <div style={{flex:1}}>
                  <div style={{fontWeight:600,marginBottom:2}}>{r.title}</div>
                  <div style={{fontSize:11,fontFamily:'var(--mono)',color:'var(--text2)'}}>
                    ID: {r.id} · {r.created_at ? format(new Date(r.created_at),'dd MMM yyyy, HH:mm') : ''}
                  </div>
                </div>
                <a href={downloadReport(r.id)} download className="btn btn-secondary btn-sm">
                  <Download size={13}/> Download JSON
                </a>
              </div>
            ))}
          </div>
        )}

        {/* Report structure info */}
        <SectionCard title="Report Structure" color="var(--purple)">
          <div style={{fontSize:12,fontFamily:'var(--mono)',color:'var(--text2)',lineHeight:2}}>
            Each report includes:<br/>
            • Site coordinates + location name (from Nominatim)<br/>
            • ML prediction: dry well class, water quality, drill depth, discharge<br/>
            • Real-time data: Open-Meteo rainfall, Open-Elevation terrain<br/>
            • Drilling recommendations + treatment requirements<br/>
            • Summary statistics: success rate, avg risk score<br/>
            • All model comparison outputs (GB vs RF vs ensemble)<br/>
            • Field notes and timestamps
          </div>
        </SectionCard>
      </div>
    </div>
  );
}