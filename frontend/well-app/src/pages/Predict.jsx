// src/pages/Predict.jsx
import { useState, useEffect, useCallback } from 'react';
import { MapContainer, TileLayer, Marker, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { fetchLocationInfo, runPrediction } from '../utils/api';
import { useStore } from '../store';
import { VerdictBox, RTChip, Loading, SectionCard, ModelComparison } from '../components/Shared';

// Fix leaflet default icon
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({ iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png', iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png', shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png' });

function MapClicker({ onPick }) {
  useMapEvents({ click: e => onPick(e.latlng.lat, e.latlng.lng) });
  return null;
}

const AQUIFER_OPTIONS = [[1,'Sandstone'],[2,'Limestone'],[3,'Hard rock / crystalline'],[4,'Alluvium'],[5,'Basalt / Deccan trap']];
const WELL_TYPES      = [[1,'Bore well'],[2,'Dug well'],[3,'Piezometer']];

export default function Predict() {
  const { formData, setFormData, addToast, setLastResult, lastResult } = useStore();
  const [locLoading, setLocLoading] = useState(false);
  const [predLoading, setPredLoading] = useState(false);
  const [locData, setLocData]   = useState(null);
  const [activeTab, setActiveTab] = useState(0);
  const [mapPos, setMapPos]     = useState([formData.latitude, formData.longitude]);

  const fetchLoc = useCallback(async (lat, lon) => {
    setLocLoading(true);
    try {
      const d = await fetchLocationInfo(lat, lon);
      setLocData(d);
      setFormData({
        latitude: lat, longitude: lon,
        location_name: d.location_name || '',
        elevation: d.elevation?.elevation ?? formData.elevation,
        slope:     d.elevation?.slope    ?? formData.slope,
        rainfall:  d.weather?.annual_rainfall_mm ?? formData.rainfall,
      });
      addToast(`Location data fetched: ${d.location_name}`, 'success');
    } catch {
      addToast('Could not fetch location data — using manual values', 'error');
    } finally {
      setLocLoading(false);
    }
  }, [formData.elevation, formData.slope, formData.rainfall, setFormData, addToast]);

  const handleMapClick = (lat, lon) => {
    setMapPos([lat, lon]);
    fetchLoc(lat, lon);
  };

  const handleCoordChange = () => {
    setMapPos([formData.latitude, formData.longitude]);
    fetchLoc(formData.latitude, formData.longitude);
  };

  const handlePredict = async () => {
    setPredLoading(true);
    try {
      const payload = {
        latitude: formData.latitude, longitude: formData.longitude,
        location_name: formData.location_name || null,
        swl: formData.swl, rainfall: formData.rainfall,
        elevation: formData.elevation, slope: formData.slope,
        ec: formData.ec, chloride: formData.chloride,
        fluoride: formData.fluoride, nitrate: formData.nitrate, iron: formData.iron,
        aquifer_material: formData.aquifer_material,
        lithology_code: formData.lithology_code, soil_code: formData.soil_code,
        well_type: formData.well_type,
        depth_of_bedrock: formData.depth_of_bedrock, draw_down: formData.draw_down,
        transmissivity: formData.transmissivity,
        storage_coefficient: formData.storage_coefficient,
        temporal_water_level: formData.temporal_water_level,
        year_of_drill: formData.year_of_drill,
        depth_of_drill: formData.depth_of_drill,
        notes: formData.notes,
      };
      const result = await runPrediction(payload);
      setLastResult(result);
      addToast('Prediction complete!', 'success');
    } catch (e) {
      addToast(`Prediction failed: ${e.message}`, 'error');
    } finally {
      setPredLoading(false);
    }
  };

  const f = (key, label, min, max, step=1, unit='') => (
    <div className="field">
      <label>{label}</label>
      <div className="slider-wrap">
        <input type="range" min={min} max={max} step={step}
          value={formData[key]}
          onChange={e => setFormData({ [key]: parseFloat(e.target.value) })} />
        <span className="slider-val">{formData[key]}{unit}</span>
      </div>
    </div>
  );

  const res = lastResult?.prediction;
  const rec = lastResult?.recommendation;

  return (
    <div style={{ display:'flex', flexDirection:'column' }}>
      <div className="page-header">
        <div className="page-title">New Prediction</div>
        <div className="page-sub">Click map to select location — real-time data auto-fetched from Open-Meteo & Open-Elevation</div>
      </div>

      <div className="gpad" style={{ display:'grid', gridTemplateColumns:'1fr 400px', gap:16 }}>

        {/* LEFT: Form */}
        <div style={{ display:'flex', flexDirection:'column', gap:12 }}>

          {/* Map */}
          <div className="card">
            <div className="card-head">
              <div className="card-dot" style={{background:'var(--blue)'}} />
              Select Location
              {locLoading && <span style={{marginLeft:8}}><Loading text="Fetching..." /></span>}
              {locData && !locLoading && <span style={{marginLeft:8}}><RTChip source="Open-Meteo + Elevation" /></span>}
            </div>
            <div style={{ height:220 }}>
              <MapContainer center={mapPos} zoom={5} style={{height:'100%',width:'100%'}}>
                <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                <MapClicker onPick={handleMapClick} />
                <Marker position={mapPos} />
              </MapContainer>
            </div>
            <div className="card-body" style={{ paddingTop:10 }}>
              <div className="g2" style={{gap:8}}>
                <div className="field">
                  <label>Latitude</label>
                  <input type="number" step="0.0001" value={formData.latitude}
                    onChange={e => setFormData({latitude:parseFloat(e.target.value)})} />
                </div>
                <div className="field">
                  <label>Longitude</label>
                  <input type="number" step="0.0001" value={formData.longitude}
                    onChange={e => setFormData({longitude:parseFloat(e.target.value)})} />
                </div>
              </div>
              <button className="btn btn-secondary btn-sm" style={{marginTop:8}} onClick={handleCoordChange}>
                Fetch Location Data
              </button>
              {locData && (
                <div style={{marginTop:8,fontSize:11,fontFamily:'var(--mono)',color:'var(--text2)'}}>
                  📍 {locData.location_name}<br/>
                  🌧 Rain: {locData.weather?.annual_rainfall_mm}mm &nbsp;·&nbsp;
                  ⛰ Elev: {locData.elevation?.elevation}m &nbsp;·&nbsp;
                  📐 Slope: {locData.elevation?.slope}°
                </div>
              )}
            </div>
          </div>

          {/* Parameter tabs */}
          <div className="card">
            <div className="card-head">
              <div className="card-dot" style={{background:'var(--amber)'}} /> Parameters
            </div>
            <div className="card-body">
              <div className="tabs" style={{marginBottom:14}}>
                {['Hydrogeological','Water Quality','Formation'].map((t,i) => (
                  <button key={i} className={`tab-btn${activeTab===i?' active':''}`} onClick={() => setActiveTab(i)}>{t}</button>
                ))}
              </div>

              {activeTab === 0 && (
                <div style={{display:'flex',flexDirection:'column',gap:10}}>
                  {f('swl',        'Static water level (mbgl)',   0,  120, 0.5, ' m')}
                  {f('rainfall',   'Annual rainfall (mm)',       500, 2000,  10, ' mm')}
                  {f('elevation',  'Elevation (m)',              100, 1000,  10, ' m')}
                  {f('slope',      'Slope (°)',                    0,  100, 0.5, '°')}
                  {f('depth_of_drill', 'Depth of drill (m)',      10,  400,   5, ' m')}
                  {f('depth_of_bedrock', 'Bedrock depth (mbgl)',   0,   50,   1, ' m')}
                  {f('draw_down',  'Draw-down (m)',                0,  100, 0.5, ' m')}
                </div>
              )}
              {activeTab === 1 && (
                <div style={{display:'flex',flexDirection:'column',gap:10}}>
                  {f('ec',       'Electrical conductivity (µS/cm)', 100, 5000, 10)}
                  {f('chloride', 'Chloride (mg/l)',                  0, 1000,  5, ' mg/l')}
                  {f('fluoride', 'Fluoride (mg/l)',                  0,    5, 0.1, ' mg/l')}
                  {f('nitrate',  'Nitrate (mg/l)',                   0,  200,  1, ' mg/l')}
                  {f('iron',     'Iron (mg/l)',                      0,    5, 0.05, ' mg/l')}
                  {f('transmissivity', 'Transmissivity (m²/day)',    0, 8000, 10)}
                </div>
              )}
              {activeTab === 2 && (
                <div style={{display:'flex',flexDirection:'column',gap:10}}>
                  <div className="field">
                    <label>Aquifer material</label>
                    <select value={formData.aquifer_material} onChange={e => setFormData({aquifer_material:parseInt(e.target.value)})}>
                      {AQUIFER_OPTIONS.map(([v,l]) => <option key={v} value={v}>{v} — {l}</option>)}
                    </select>
                  </div>
                  <div className="field">
                    <label>Well type</label>
                    <select value={formData.well_type} onChange={e => setFormData({well_type:parseInt(e.target.value)})}>
                      {WELL_TYPES.map(([v,l]) => <option key={v} value={v}>{v} — {l}</option>)}
                    </select>
                  </div>
                  {f('storage_coefficient', 'Storage coefficient', 0.00001, 0.1, 0.0001)}
                  {f('temporal_water_level','Temporal water level',0,60,0.5,' m')}
                  <div className="field">
                    <label>Notes</label>
                    <textarea value={formData.notes} onChange={e => setFormData({notes:e.target.value})} placeholder="Field observations, site notes..." />
                  </div>
                </div>
              )}
            </div>
          </div>

          <button className="btn btn-primary" style={{padding:'11px 0',fontSize:14,justifyContent:'center'}}
            onClick={handlePredict} disabled={predLoading}>
            {predLoading ? <><div className="spinner" /> Running ML Models...</> : '▶ Run Full Prediction'}
          </button>
        </div>

        {/* RIGHT: Results */}
        <div style={{ display:'flex', flexDirection:'column', gap:12 }}>

          {!res && !predLoading && (
            <div style={{background:'var(--bg2)',border:'1px solid var(--border)',borderRadius:'var(--r)',padding:32,textAlign:'center',color:'var(--text2)',fontFamily:'var(--mono)',fontSize:12}}>
              <div style={{fontSize:32,marginBottom:8}}>🔍</div>
              Click map + run prediction to see results here
            </div>
          )}
          {predLoading && <div className="card"><div className="card-body"><Loading text="Running 12 ML models..." /></div></div>}

          {res && (
            <>
              <VerdictBox result={res} />

              {/* Real-time data */}
              {lastResult?.realtime_data && (
                <SectionCard title="Real-Time API Data" color="var(--green)">
                  <div style={{display:'flex',flexDirection:'column',gap:6,fontSize:12,fontFamily:'var(--mono)'}}>
                    <div style={{display:'flex',justifyContent:'space-between'}}>
                      <span style={{color:'var(--text2)'}}>Rainfall (est.)</span>
                      <span>{lastResult.realtime_data.weather?.annual_rainfall_mm} mm/yr</span>
                    </div>
                    <div style={{display:'flex',justifyContent:'space-between'}}>
                      <span style={{color:'var(--text2)'}}>Elevation</span>
                      <span>{lastResult.realtime_data.elevation?.elevation} m</span>
                    </div>
                    <div style={{display:'flex',justifyContent:'space-between'}}>
                      <span style={{color:'var(--text2)'}}>Slope</span>
                      <span>{lastResult.realtime_data.elevation?.slope}°</span>
                    </div>
                    <div style={{display:'flex',justifyContent:'space-between'}}>
                      <span style={{color:'var(--text2)'}}>Temp</span>
                      <span>{lastResult.realtime_data.weather?.current_temp_c}°C</span>
                    </div>
                    <div style={{display:'flex',justifyContent:'space-between'}}>
                      <span style={{color:'var(--text2)'}}>Soil moisture (deep)</span>
                      <span>{lastResult.realtime_data.groundwater?.soil_moisture_deep}</span>
                    </div>
                    <div style={{display:'flex',justifyContent:'space-between',borderTop:'1px solid var(--border)',paddingTop:6,marginTop:4}}>
                      <span style={{color:'var(--text2)'}}>Source</span>
                      <RTChip source="Open-Meteo + Elevation" />
                    </div>
                  </div>
                </SectionCard>
              )}

              {/* Recommendation */}
              {rec && (
                <SectionCard title="Drilling Recommendation" color="var(--amber)">
                  <div style={{display:'flex',flexDirection:'column',gap:8,fontSize:12}}>
                    <div style={{background:'var(--bg)',borderRadius:'var(--rs)',padding:'10px 12px'}}>
                      <div style={{fontFamily:'var(--mono)',color:'var(--text2)',fontSize:10,marginBottom:4}}>AQUIFER TYPE</div>
                      <div style={{fontWeight:600}}>{rec.aquifer_type}</div>
                    </div>
                    <div style={{background:'var(--bg)',borderRadius:'var(--rs)',padding:'10px 12px'}}>
                      <div style={{fontFamily:'var(--mono)',color:'var(--text2)',fontSize:10,marginBottom:4}}>TECHNIQUE</div>
                      <div style={{fontWeight:600}}>{rec.technique}</div>
                      {rec.offset_rig && <div style={{color:'var(--amber)',fontSize:10,marginTop:4,fontFamily:'var(--mono)'}}>⚠ Offset rig required (slope &gt;15°)</div>}
                    </div>
                    <div className="g2" style={{gap:8}}>
                      <div style={{background:'var(--bg)',borderRadius:'var(--rs)',padding:'10px 12px'}}>
                        <div style={{fontFamily:'var(--mono)',color:'var(--text2)',fontSize:10,marginBottom:4}}>TARGET ZONE</div>
                        <div style={{fontFamily:'var(--mono)',color:'var(--blue)',fontWeight:600}}>{rec.target_zone_top}–{rec.target_zone_bot} m</div>
                      </div>
                      <div style={{background:'var(--bg)',borderRadius:'var(--rs)',padding:'10px 12px'}}>
                        <div style={{fontFamily:'var(--mono)',color:'var(--text2)',fontSize:10,marginBottom:4}}>CASING</div>
                        <div style={{fontSize:11}}>{rec.casing}</div>
                      </div>
                    </div>
                    {rec.treatment?.length > 0 && (
                      <div>
                        <div style={{fontFamily:'var(--mono)',color:'var(--text2)',fontSize:10,marginBottom:6}}>TREATMENT REQUIRED</div>
                        {rec.treatment.map((t,i) => (
                          <div key={i} style={{fontSize:11,padding:'4px 0',borderBottom:'1px solid var(--border)',display:'flex',alignItems:'center',gap:6}}>
                            <div style={{width:4,height:4,borderRadius:'50%',background:t.includes('Standard')?'var(--green)':'var(--amber)',flexShrink:0}} />
                            {t}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </SectionCard>
              )}

              {/* Model comparison */}
              {res.model_comparison && (
                <SectionCard title="Model Comparison" color="var(--purple)">
                  <ModelComparison comparison={res.model_comparison} />
                </SectionCard>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}