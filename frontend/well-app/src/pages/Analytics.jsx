// src/pages/Analytics.jsx
import { useEffect, useState } from 'react';
import { getStats, getHistory } from '../utils/api';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, ScatterChart, Scatter,
  PieChart, Pie, Cell, RadarChart, Radar, PolarGrid, PolarAngleAxis } from 'recharts';
import { Loading, SectionCard, MetricCard } from '../components/Shared';

const COLORS = ['#f85149','#d29922','#3fb950','#58a6ff','#bc8cff'];
const TT_STYLE = { background:'var(--bg2)', border:'1px solid var(--border)', borderRadius:6, fontSize:11, fontFamily:'var(--mono)' };

export default function Analytics() {
  const [stats, setStats] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([getStats(), getHistory(200)]).then(([s, h]) => {
      setStats(s); setHistory(h.items || []); setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  if (loading) return <div className="gpad"><Loading /></div>;
  if (!stats || !history.length) return (
    <div className="gpad" style={{color:'var(--text2)',fontFamily:'var(--mono)',fontSize:13}}>
      No data yet — run predictions first.
    </div>
  );

  // Build aquifer dist
  const aqMap = {1:'Sandstone',2:'Limestone',3:'Hard rock',4:'Alluvium',5:'Basalt'};
  const aqCounts = {};
  history.forEach(r => {
    const k = aqMap[r.aquifer_material] || 'Unknown';
    aqCounts[k] = (aqCounts[k]||0) + 1;
  });
  const aqData = Object.entries(aqCounts).map(([name,value]) => ({name,value}));

  // SWL distribution bins
  const swlBins = {'0-10':0,'10-20':0,'20-30':0,'30-50':0,'50+':0};
  history.forEach(r => {
    const v = r.swl||0;
    if(v<10) swlBins['0-10']++;
    else if(v<20) swlBins['10-20']++;
    else if(v<30) swlBins['20-30']++;
    else if(v<50) swlBins['30-50']++;
    else swlBins['50+']++;
  });
  const swlData = Object.entries(swlBins).map(([name,value])=>({name,value}));

  // Risk distribution
  const riskBins = {'0-2 (Low)':0,'3-5 (Mid)':0,'6+ (High)':0};
  history.forEach(r=>{
    const s=r.risk_score||0;
    if(s<=2) riskBins['0-2 (Low)']++;
    else if(s<=5) riskBins['3-5 (Mid)']++;
    else riskBins['6+ (High)']++;
  });
  const riskData = Object.entries(riskBins).map(([name,value])=>({name,value}));

  // Scatter: SWL vs depth
  const scatterData = history.map(r=>({
    x: +(r.swl||0).toFixed(1), y: +(r.drill_depth||0).toFixed(0),
    dry: r.dry_label==='DRY WELL'
  }));

  // Radar data for model performance
  const radarData = [
    {subject:'Dry well acc',A:0.983},
    {subject:'Water quality acc',A:0.999},
    {subject:'Depth R²',A:0.981},
    {subject:'Yield R²',A:0.646},
    {subject:'CV score',A:0.976},
  ];

  return (
    <div style={{ display:'flex', flexDirection:'column' }}>
      <div className="page-header">
        <div className="page-title">Analytics</div>
        <div className="page-sub">Statistical breakdown of {history.length} well assessments</div>
      </div>

      <div className="gpad" style={{ display:'flex', flexDirection:'column', gap:16 }}>

        <div className="g4">
          <MetricCard label="Avg Depth"   value={`${stats.avg_drill_depth_m}m`} sub="recommended drill" />
          <MetricCard label="Avg Yield"   value={`${stats.avg_discharge_lps} lps`} sub="discharge estimate" />
          <MetricCard label="Success Rate" value={`${Math.round((stats.successful_wells||0)/Math.max(stats.total_predictions,1)*100)}%`} sub="of all sites" color="var(--green)" />
          <MetricCard label="Poor Quality" value={stats.water_quality.poor} sub="sites need treatment" color="var(--red)" />
        </div>

        <div className="g2">
          <SectionCard title="Static Water Level Distribution" color="var(--blue)">
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={swlData} margin={{top:5,right:10,left:-20,bottom:5}}>
                <XAxis dataKey="name" tick={{fontSize:10,fill:'var(--text2)',fontFamily:'var(--mono)'}} axisLine={false} tickLine={false} />
                <YAxis tick={{fontSize:10,fill:'var(--text2)',fontFamily:'var(--mono)'}} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={TT_STYLE} />
                <Bar dataKey="value" radius={[3,3,0,0]} fill="var(--blue)" />
              </BarChart>
            </ResponsiveContainer>
          </SectionCard>

          <SectionCard title="Risk Score Distribution" color="var(--red)">
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={riskData} margin={{top:5,right:10,left:-20,bottom:5}}>
                <XAxis dataKey="name" tick={{fontSize:10,fill:'var(--text2)',fontFamily:'var(--mono)'}} axisLine={false} tickLine={false} />
                <YAxis tick={{fontSize:10,fill:'var(--text2)',fontFamily:'var(--mono)'}} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={TT_STYLE} />
                <Bar dataKey="value" radius={[3,3,0,0]}>
                  {riskData.map((d,i)=><Cell key={i} fill={COLORS[i]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </SectionCard>
        </div>

        <div className="g2">
          <SectionCard title="Aquifer Type Breakdown" color="var(--purple)">
            <div style={{display:'flex',alignItems:'center',gap:12}}>
              <ResponsiveContainer width={160} height={160}>
                <PieChart>
                  <Pie data={aqData} cx={75} cy={75} innerRadius={40} outerRadius={65} dataKey="value" paddingAngle={2}>
                    {aqData.map((e,i)=><Cell key={i} fill={COLORS[i%COLORS.length]} />)}
                  </Pie>
                  <Tooltip contentStyle={TT_STYLE} />
                </PieChart>
              </ResponsiveContainer>
              <div style={{display:'flex',flexDirection:'column',gap:7}}>
                {aqData.map((d,i)=>(
                  <div key={i} style={{display:'flex',alignItems:'center',gap:8,fontSize:11}}>
                    <div style={{width:7,height:7,borderRadius:'50%',background:COLORS[i%COLORS.length],flexShrink:0}} />
                    <span style={{color:'var(--text2)',fontFamily:'var(--mono)'}}>{d.name}</span>
                    <span style={{color:'var(--text)',fontWeight:600,marginLeft:'auto',fontFamily:'var(--mono)'}}>{d.value}</span>
                  </div>
                ))}
              </div>
            </div>
          </SectionCard>

          <SectionCard title="Model Performance (Training)" color="var(--green)">
            <ResponsiveContainer width="100%" height={180}>
              <RadarChart data={radarData} cx="50%" cy="50%" outerRadius={70}>
                <PolarGrid stroke="var(--border)" />
                <PolarAngleAxis dataKey="subject" tick={{fontSize:9,fill:'var(--text2)',fontFamily:'var(--mono)'}} />
                <Radar name="Score" dataKey="A" stroke="var(--green)" fill="var(--green)" fillOpacity={0.15} />
                <Tooltip contentStyle={TT_STYLE} formatter={v=>[v.toFixed(3),'Score']} />
              </RadarChart>
            </ResponsiveContainer>
            <div style={{fontSize:10,fontFamily:'var(--mono)',color:'var(--text3)',marginTop:4,textAlign:'center'}}>
              Trained on your finaldata.csv (6836 wells)
            </div>
          </SectionCard>
        </div>

        {/* SWL vs Depth scatter */}
        {scatterData.length > 1 && (
          <SectionCard title="SWL vs Recommended Depth (scatter)" color="var(--amber)">
            <ResponsiveContainer width="100%" height={200}>
              <ScatterChart margin={{top:10,right:20,left:-10,bottom:10}}>
                <XAxis dataKey="x" name="SWL" tick={{fontSize:10,fill:'var(--text2)',fontFamily:'var(--mono)'}} label={{value:'SWL (m)',position:'insideBottom',offset:-5,fill:'var(--text2)',fontSize:10}} axisLine={false} tickLine={false} />
                <YAxis dataKey="y" name="Depth" tick={{fontSize:10,fill:'var(--text2)',fontFamily:'var(--mono)'}} label={{value:'Depth (m)',angle:-90,position:'insideLeft',fill:'var(--text2)',fontSize:10}} axisLine={false} tickLine={false} />
                <Tooltip cursor={{strokeDasharray:'3 3',stroke:'var(--border2)'}} contentStyle={TT_STYLE} formatter={(v,n)=>[v,n==='x'?'SWL':'Depth']} />
                <Scatter data={scatterData.filter(d=>!d.dry)} fill="var(--green)" opacity={0.7} name="Successful" />
                <Scatter data={scatterData.filter(d=>d.dry)} fill="var(--red)" opacity={0.8} name="Dry" />
              </ScatterChart>
            </ResponsiveContainer>
            <div style={{display:'flex',gap:16,marginTop:6,fontSize:10,fontFamily:'var(--mono)',color:'var(--text2)'}}>
              <span><span style={{color:'var(--green)'}}>●</span> Successful</span>
              <span><span style={{color:'var(--red)'}}>●</span> Dry well</span>
            </div>
          </SectionCard>
        )}
      </div>
    </div>
  );
}