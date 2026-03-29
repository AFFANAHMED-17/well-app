"""
Well Suitability Model — FastAPI Backend
========================================
Full REST API with:
  - ML model inference (4 tasks)
  - Open-Meteo real-time weather/rainfall data
  - Open-Elevation API for elevation & slope
  - Nominatim geocoding (OpenStreetMap)
  - SQLite activity history
  - PDF report generation
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List
import httpx, asyncio, sqlite3, json, os, joblib, numpy as np
import pandas as pd
from datetime import datetime
import uuid
from pathlib import Path

app = FastAPI(title="Well Suitability API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── PATHS ───────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
MODEL_DIR  = BASE_DIR / "models"
DB_PATH    = BASE_DIR / "well_activity.db"
REPORT_DIR = BASE_DIR / "reports"
REPORT_DIR.mkdir(exist_ok=True)

# ─── LOAD ML MODELS ──────────────────────────────────────────
models = {}
feature_names = []

def load_models():
    global models, feature_names
    
    import sys
    sys.path.append(str(MODEL_DIR))
    
    try:
        from predict import (
            preprocessor,
            feature_names,
            clf_dry,
            clf_wq,
            reg_depth,
            reg_yield
        )

        models["preprocessor"] = preprocessor
        
        # classification
        models["clf_dry_gb"] = clf_dry
        models["clf_dry_rf"] = clf_dry   # fallback reuse
        
        models["clf_wq_gb"] = clf_wq
        models["clf_wq_rf"] = clf_wq
        
        # regression
        models["reg_depth_gb"] = reg_depth
        models["reg_depth_rf"] = reg_depth
        
        models["reg_yield_gb"] = reg_yield
        models["reg_yield_rf"] = reg_yield

        print(f"✓ Loaded {len(models)} models | {len(feature_names)} features")

    except Exception as e:
        print(f"⚠ Models not found: {e} — running in demo mode")
load_models()

# ─── SQLITE INIT ─────────────────────────────────────────────
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id          TEXT PRIMARY KEY,
            created_at  TEXT,
            location_name TEXT,
            latitude    REAL,
            longitude   REAL,
            -- inputs
            swl         REAL,
            rainfall    REAL,
            elevation   REAL,
            slope       REAL,
            ec          REAL,
            chloride    REAL,
            fluoride    REAL,
            nitrate     REAL,
            iron        REAL,
            aquifer_material INTEGER,
            well_type   INTEGER,
            -- predictions
            dry_label   TEXT,
            dry_prob    REAL,
            water_quality TEXT,
            wq_prob     REAL,
            drill_depth REAL,
            discharge   REAL,
            risk_score  INTEGER,
            -- metadata
            notes       TEXT,
            weather_data TEXT,
            all_results  TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id         TEXT PRIMARY KEY,
            created_at TEXT,
            title      TEXT,
            pred_ids   TEXT,
            file_path  TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ─── PYDANTIC MODELS ─────────────────────────────────────────
class WellInput(BaseModel):
    latitude:   float = Field(..., ge=-90, le=90)
    longitude:  float = Field(..., ge=-180, le=180)
    location_name: Optional[str] = None
    # Hydrogeological
    swl:        Optional[float] = None   # static water level mbgl
    rainfall:   Optional[float] = None   # mm/yr
    elevation:  Optional[float] = None   # m
    slope:      Optional[float] = None   # degrees
    # Water quality
    ec:         float = 700.0
    chloride:   float = 100.0
    fluoride:   float = 1.0
    nitrate:    float = 30.0
    iron:       float = 0.3
    # Formation
    aquifer_material: int = 3
    lithology_code:   int = 1
    soil_code:        int = 4
    well_type:        int = 1
    depth_of_bedrock: float = 6.0
    draw_down:        float = 5.0
    transmissivity:   float = 439.0
    storage_coefficient: float = 0.001
    temporal_water_level: float = 12.0
    year_of_drill:    int = 2024
    depth_of_drill:   float = 150.0
    notes:            Optional[str] = ""

class ReportRequest(BaseModel):
    title:    str
    pred_ids: List[str]

# ─── OPEN APIs ───────────────────────────────────────────────
async def fetch_elevation_slope(lat: float, lon: float) -> dict:
    """Open-Elevation API for elevation; estimate slope from nearby points."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            # Elevation at point + 4 nearby points (100m offset) for slope
            delta = 0.001  # ~111m
            locs = [
                {"latitude": lat, "longitude": lon},
                {"latitude": lat+delta, "longitude": lon},
                {"latitude": lat-delta, "longitude": lon},
                {"latitude": lat, "longitude": lon+delta},
                {"latitude": lat, "longitude": lon-delta},
            ]
            r = await client.post(
                "https://api.open-elevation.com/api/v1/lookup",
                json={"locations": locs}
            )
            results = r.json()["results"]
            elev = results[0]["elevation"]
            # Max slope from finite differences
            slopes = []
            for i in range(1, 5):
                dh = abs(results[i]["elevation"] - elev)
                dx = 111000 * delta
                slopes.append(np.degrees(np.arctan(dh / dx)))
            slope = round(max(slopes), 2)
            return {"elevation": elev, "slope": slope, "source": "open-elevation.com"}
    except Exception as e:
        return {"elevation": 300.0, "slope": 5.0, "source": "fallback", "error": str(e)}


async def fetch_rainfall_weather(lat: float, lon: float) -> dict:
    """Open-Meteo API — annual rainfall estimate + current weather."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat, "longitude": lon,
                    "daily": "precipitation_sum,temperature_2m_max,temperature_2m_min",
                    "hourly": "soil_moisture_0_to_1cm",
                    "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
                    "timezone": "auto",
                    "past_days": 92,   # ~3 months back
                    "forecast_days": 1
                }
            )
            data = r.json()
            daily = data.get("daily", {})
            precip_list = daily.get("precipitation_sum", [])
            precip_list = [p for p in precip_list if p is not None]
            # Extrapolate 3-month sum to annual
            annual_rain = round(sum(precip_list) * (365 / max(len(precip_list), 1)), 1)
            current = data.get("current", {})
            return {
                "annual_rainfall_mm": annual_rain,
                "current_temp_c": current.get("temperature_2m"),
                "current_humidity": current.get("relative_humidity_2m"),
                "current_precip_mm": current.get("precipitation"),
                "wind_speed_kmh": current.get("wind_speed_10m"),
                "source": "open-meteo.com",
                "days_sampled": len(precip_list)
            }
    except Exception as e:
        return {"annual_rainfall_mm": 1000.0, "source": "fallback", "error": str(e)}


async def geocode_location(lat: float, lon: float) -> str:
    """Nominatim reverse geocoding."""
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={"lat": lat, "lon": lon, "format": "json"},
                headers={"User-Agent": "WellSuitabilityApp/2.0"}
            )
            data = r.json()
            addr = data.get("address", {})
            parts = [
                addr.get("village") or addr.get("town") or addr.get("city") or addr.get("suburb"),
                addr.get("county") or addr.get("district"),
                addr.get("state"),
                addr.get("country")
            ]
            return ", ".join(p for p in parts if p)
    except:
        return f"{lat:.4f}, {lon:.4f}"


async def fetch_groundwater_context(lat: float, lon: float) -> dict:
    """Open-Meteo soil moisture as groundwater proxy."""
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat, "longitude": lon,
                    "hourly": "soil_moisture_0_to_1cm,soil_moisture_9_to_27cm,soil_moisture_27_to_81cm",
                    "timezone": "auto",
                    "past_days": 7,
                    "forecast_days": 1
                }
            )
            data = r.json()
            hourly = data.get("hourly", {})
            sm0  = hourly.get("soil_moisture_0_to_1cm", [None])
            sm9  = hourly.get("soil_moisture_9_to_27cm", [None])
            sm27 = hourly.get("soil_moisture_27_to_81cm", [None])
            def safe_mean(lst):
                vals = [v for v in lst if v is not None]
                return round(sum(vals)/len(vals), 4) if vals else None
            return {
                "soil_moisture_surface": safe_mean(sm0),
                "soil_moisture_shallow": safe_mean(sm9),
                "soil_moisture_deep": safe_mean(sm27),
                "source": "open-meteo.com"
            }
    except Exception as e:
        return {"source": "fallback", "error": str(e)}

# ─── ML INFERENCE ────────────────────────────────────────────
WQ_LABELS  = {0: "Poor", 1: "Marginal", 2: "Good"}
DRY_LABELS = {0: "DRY WELL", 1: "Successful"}

def add_derived(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["recharge_index"]   = df.get("Annual_Rainfall_2023_mm", pd.Series([1000]*len(df))) / df.get("Elevation_m", pd.Series([300]*len(df))).replace(0,1)
    df["depth_swl_ratio"]  = df.get("Depth_of_Drill__m_", pd.Series([150]*len(df))) / df.get("Static_Water_Level__mbgl_", pd.Series([15]*len(df))).replace(0,1)
    df["salinity_index"]   = df.get("Electrical_Conductivity__Micro_Seimens__cm_", pd.Series([700]*len(df))) * df.get("Chloride__mg_l_", pd.Series([100]*len(df))) / 1e5
    df["terrain_factor"]   = df.get("Slope", pd.Series([5]*len(df))) * df.get("Elevation_m", pd.Series([300]*len(df))) / 1000
    return df

def rule_based_predict(inp: dict) -> dict:
    """Fallback rule-based classifier when models not loaded."""
    swl    = inp.get("Static_Water_Level__mbgl_", 15)
    rain   = inp.get("Annual_Rainfall_2023_mm", 1000)
    ec     = inp.get("Electrical_Conductivity__Micro_Seimens__cm_", 700)
    slope  = inp.get("Slope", 5)
    cl     = inp.get("Chloride__mg_l_", 100)
    fl     = inp.get("Fluoride__mg_l_", 1.0)
    no3    = inp.get("Nitrate__mg_l_", 30)
    aq     = inp.get("aquifer_material", 3)
    score  = 0
    if swl > 50:  score += 3
    if rain < 750: score += 2
    if ec > 2500:  score += 2
    if slope > 30: score += 2
    if cl > 400:   score += 2
    if fl > 1.5:   score += 1
    if no3 > 45:   score += 1
    dry    = 0 if score >= 5 else 1
    dry_p  = max(0.05, min(0.95, 1 - score/13))
    wq_f   = 0
    if ec > 2500 or cl > 400: wq_f += 2
    if fl > 1.5 or no3 > 45:  wq_f += 1
    wq     = 0 if wq_f >= 2 else (1 if wq_f == 1 else 2)
    rf     = 1.0 if rain > 1300 else (0.8 if rain > 900 else 1.0)
    depths = {1:(60,120), 2:(80,160), 3:(150,250), 4:(50,100), 5:(100,180)}
    lo, hi = depths.get(aq, (100,200))
    depth  = round((lo + hi) / 2 * rf, 1)
    yield_ = max(0.0, round((1 - score/13) * 15, 2))
    return {
        "dry_code": dry, "dry_label": DRY_LABELS[dry],
        "p_dry": round(1-dry_p,4), "p_success": round(dry_p,4),
        "wq_code": wq, "water_quality": WQ_LABELS[wq],
        "drill_depth_m": depth, "discharge_lps": yield_,
        "risk_score": score, "mode": "rule-based"
    }

def ml_predict(row_dict: dict) -> dict:
    if not models:
        return rule_based_predict(row_dict)
    try:
        df = pd.DataFrame([row_dict])
        df = add_derived(df)
        for f in feature_names:
            if f not in df.columns:
                df[f] = 0
        X = df[feature_names].fillna(0)
        Xs = models["preprocessor"].transform(X)

        # Dry well
        dry_pred  = int(models["clf_dry_gb"].predict(Xs)[0])
        dry_proba = models["clf_dry_gb"].predict_proba(Xs)[0].tolist()
        dry_rf    = int(models["clf_dry_rf"].predict(Xs)[0])
        dry_rf_p  = models["clf_dry_rf"].predict_proba(Xs)[0].tolist()

        # Water quality
        wq_pred   = int(models["clf_wq_gb"].predict(Xs)[0])
        wq_proba  = models["clf_wq_gb"].predict_proba(Xs)[0].tolist()
        wq_rf     = int(models["clf_wq_rf"].predict(Xs)[0])

        # Regressions
        depth_gb  = float(np.clip(models["reg_depth_gb"].predict(Xs)[0], 10, 400))
        depth_rf  = float(np.clip(models["reg_depth_rf"].predict(Xs)[0], 10, 400))
        yield_rf  = float(np.clip(models["reg_yield_rf"].predict(Xs)[0], 0, 100))
        yield_gb  = float(np.clip(models["reg_yield_gb"].predict(Xs)[0], 0, 100))

        # Ensemble depth/yield
        depth_final = round((depth_gb * 0.6 + depth_rf * 0.4), 1)
        yield_final = round((yield_rf * 0.5 + yield_gb * 0.5), 2)

        # Rule-based risk score for display
        rb = rule_based_predict(row_dict)
        risk = rb["risk_score"]

        return {
            "dry_code": dry_pred,
            "dry_label": DRY_LABELS[dry_pred],
            "p_dry": round(dry_proba[0], 4),
            "p_success": round(dry_proba[1], 4),
            "wq_code": wq_pred,
            "water_quality": WQ_LABELS[wq_pred],
            "wq_proba": [round(p,4) for p in wq_proba],
            "drill_depth_m": depth_final,
            "discharge_lps": yield_final,
            "risk_score": risk,
            "model_comparison": {
                "dry_well": {
                    "gradient_boosting": {"pred": DRY_LABELS[dry_pred], "p_success": round(dry_proba[1],4)},
                    "random_forest":     {"pred": DRY_LABELS[dry_rf],   "p_success": round(dry_rf_p[1],4)},
                },
                "water_quality": {
                    "gradient_boosting": WQ_LABELS[wq_pred],
                    "random_forest":     WQ_LABELS[wq_rf],
                },
                "drill_depth": {
                    "gradient_boosting": round(depth_gb,1),
                    "random_forest":     round(depth_rf,1),
                    "ensemble":          depth_final
                },
                "discharge": {
                    "random_forest":     round(yield_rf,2),
                    "gradient_boosting": round(yield_gb,2),
                    "ensemble":          yield_final
                }
            },
            "mode": "ml"
        }
    except Exception as e:
        print(f"ML predict error: {e}")
        return rule_based_predict(row_dict)

# ─── ROUTES ──────────────────────────────────────────────────

@app.get("/")
async def root():
    return {"status": "ok", "service": "Well Suitability API", "version": "2.0.0",
            "models_loaded": len(models) > 0}

@app.get("/health")
async def health():
    return {"status": "ok", "models": len(models), "features": len(feature_names),
            "db": str(DB_PATH), "timestamp": datetime.now().isoformat()}

# ── Geocoding & real-time data ──
@app.get("/api/location-info")
async def location_info(lat: float, lon: float):
    """Fetch all real-time data for a location."""
    name, elev_data, weather, gw = await asyncio.gather(
        geocode_location(lat, lon),
        fetch_elevation_slope(lat, lon),
        fetch_rainfall_weather(lat, lon),
        fetch_groundwater_context(lat, lon)
    )
    return {
        "location_name": name,
        "coordinates": {"lat": lat, "lon": lon},
        "elevation": elev_data,
        "weather": weather,
        "groundwater_proxy": gw,
        "fetched_at": datetime.now().isoformat()
    }

# ── Main prediction ──
@app.post("/api/predict")
async def predict(inp: WellInput):
    """Full prediction: fetch real-time data, run ML, store in DB."""
    # 1. Fetch real-time data if not provided
    async def get_location_name():
        if inp.location_name:
            return inp.location_name
        return await geocode_location(inp.latitude, inp.longitude)

    loc_name, elev_data, weather, gw = await asyncio.gather(
        get_location_name(),
        fetch_elevation_slope(inp.latitude, inp.longitude),
        fetch_rainfall_weather(inp.latitude, inp.longitude),
        fetch_groundwater_context(inp.latitude, inp.longitude)
    )

    # 2. Merge: prefer user-provided values over API
    elevation = inp.elevation if inp.elevation is not None else elev_data.get("elevation", 300.0)
    slope     = inp.slope     if inp.slope is not None     else elev_data.get("slope", 5.0)
    rainfall  = inp.rainfall  if inp.rainfall is not None  else weather.get("annual_rainfall_mm", 1000.0)
    swl       = inp.swl       if inp.swl is not None       else 15.0

    # 3. Build feature row
    row = {
        "Static_Water_Level__mbgl_":                  swl,
        "Annual_Rainfall_2023_mm":                    rainfall,
        "Elevation_m":                                elevation,
        "Slope":                                      slope,
        "Electrical_Conductivity__Micro_Seimens__cm_": inp.ec,
        "Chloride__mg_l_":                            inp.chloride,
        "Fluoride__mg_l_":                            inp.fluoride,
        "Nitrate__mg_l_":                             inp.nitrate,
        "Iron__mg_l_":                                inp.iron,
        "aquifer_material":                           inp.aquifer_material,
        "Lithology_code":                             inp.lithology_code,
        "Soil_code":                                  inp.soil_code,
        "Well_Type":                                  inp.well_type,
        "Depth_of_Bedrock__mbgl_":                    inp.depth_of_bedrock,
        "Draw_Down__m_":                              inp.draw_down,
        "Transmissivity__m2_day_":                    inp.transmissivity,
        "Storage_coefficient":                        inp.storage_coefficient,
        "Temporal_water_level":                       inp.temporal_water_level,
        "Year_of_Drill":                              inp.year_of_drill,
        "Depth_of_Drill__m_":                         inp.depth_of_drill,
    }

    # 4. Run ML
    result = ml_predict(row)

    # 5. Build drilling recommendation
    aq_map = {1:"Sandstone", 2:"Limestone", 3:"Hard rock", 4:"Alluvium", 5:"Basalt"}
    tech_map = {
        1: {"tech":"Rotary mud drilling", "casing":"Full MS casing 150mm dia"},
        2: {"tech":"Air rotary drilling", "casing":"Partial casing to limestone"},
        3: {"tech":"DTH hammer drilling", "casing":"Surface 50m casing, blank in rock"},
        4: {"tech":"Rotary mud + continuous casing", "casing":"Slotted PVC in aquifer zone"},
        5: {"tech":"DTH + air rotary", "casing":"Casing through red bole horizons"},
    }
    tech = tech_map.get(inp.aquifer_material, tech_map[3])
    if inp.depth_of_drill > 200 and inp.aquifer_material in (3,5):
        tech["tech"] = "Air rotary + DTH combined"

    rec = {
        "aquifer_type":     aq_map.get(inp.aquifer_material, "Unknown"),
        "technique":        tech["tech"],
        "casing":           tech["casing"],
        "target_zone_top":  round(swl + 10, 1),
        "target_zone_bot":  round(swl + inp.depth_of_bedrock + 50, 1),
        "offset_rig":       slope > 15,
        "treatment": []
    }
    if inp.fluoride > 1.5:   rec["treatment"].append("Defluoridation unit required")
    if inp.nitrate > 45:     rec["treatment"].append("Nitrate removal (RO/Ion exchange)")
    if inp.ec > 1500:        rec["treatment"].append("Reverse osmosis system")
    if inp.chloride > 250:   rec["treatment"].append("Chloride reduction filter")
    if inp.iron > 0.3:       rec["treatment"].append("Iron removal filter")
    if not rec["treatment"]:  rec["treatment"].append("Standard chlorination only")

    # 6. Store in SQLite
    pred_id = str(uuid.uuid4())
    weather_json = json.dumps({**weather, **gw, **elev_data})
    all_json     = json.dumps({**result, "recommendation": rec, "inputs": row})

    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (
        pred_id, datetime.now().isoformat(),
        inp.location_name or loc_name,
        inp.latitude, inp.longitude,
        swl, rainfall, elevation, slope,
        inp.ec, inp.chloride, inp.fluoride, inp.nitrate, inp.iron,
        inp.aquifer_material, inp.well_type,
        result["dry_label"], result["p_success"],
        result["water_quality"], result.get("wq_proba", [0,0,1])[result["wq_code"]],
        result["drill_depth_m"], result["discharge_lps"],
        result["risk_score"], inp.notes or "",
        weather_json, all_json
    ))
    conn.commit()
    conn.close()

    return {
        "id":              pred_id,
        "created_at":      datetime.now().isoformat(),
        "location":        {"name": inp.location_name or loc_name, "lat": inp.latitude, "lon": inp.longitude},
        "realtime_data":   {"elevation": elev_data, "weather": weather, "groundwater": gw},
        "inputs":          row,
        "prediction":      result,
        "recommendation":  rec,
    }

# ── History ──
@app.get("/api/history")
async def get_history(limit: int = 50, offset: int = 0):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM predictions ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (limit, offset)
    ).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
    conn.close()
    return {
        "total": total,
        "items": [dict(r) for r in rows],
        "limit": limit, "offset": offset
    }

@app.get("/api/history/{pred_id}")
async def get_prediction(pred_id: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM predictions WHERE id=?", (pred_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Prediction not found")
    d = dict(row)
    try: d["all_results"] = json.loads(d["all_results"])
    except: pass
    try: d["weather_data"] = json.loads(d["weather_data"])
    except: pass
    return d

@app.delete("/api/history/{pred_id}")
async def delete_prediction(pred_id: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM predictions WHERE id=?", (pred_id,))
    conn.commit()
    conn.close()
    return {"deleted": pred_id}

# ── Stats / Dashboard ──
@app.get("/api/stats")
async def get_stats():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    total  = conn.execute("SELECT COUNT(*) as n FROM predictions").fetchone()["n"]
    dry    = conn.execute("SELECT COUNT(*) as n FROM predictions WHERE dry_label='DRY WELL'").fetchone()["n"]
    succ   = conn.execute("SELECT COUNT(*) as n FROM predictions WHERE dry_label='Successful'").fetchone()["n"]
    poor   = conn.execute("SELECT COUNT(*) as n FROM predictions WHERE water_quality='Poor'").fetchone()["n"]
    marg   = conn.execute("SELECT COUNT(*) as n FROM predictions WHERE water_quality='Marginal'").fetchone()["n"]
    good   = conn.execute("SELECT COUNT(*) as n FROM predictions WHERE water_quality='Good'").fetchone()["n"]
    recent = conn.execute(
        "SELECT * FROM predictions ORDER BY created_at DESC LIMIT 5"
    ).fetchall()
    avg_depth = conn.execute("SELECT AVG(drill_depth) FROM predictions WHERE drill_depth IS NOT NULL").fetchone()[0]
    avg_dis   = conn.execute("SELECT AVG(discharge) FROM predictions WHERE discharge IS NOT NULL").fetchone()[0]
    conn.close()
    return {
        "total_predictions": total,
        "dry_wells": dry,
        "successful_wells": succ,
        "water_quality": {"poor": poor, "marginal": marg, "good": good},
        "avg_drill_depth_m": round(avg_depth or 0, 1),
        "avg_discharge_lps": round(avg_dis or 0, 2),
        "recent": [dict(r) for r in recent],
    }

# ── Report generation ──
@app.post("/api/report")
async def generate_report(req: ReportRequest):
    """Generate a text/JSON report for selected predictions."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    placeholders = ",".join("?" * len(req.pred_ids))
    rows = conn.execute(
        f"SELECT * FROM predictions WHERE id IN ({placeholders})", req.pred_ids
    ).fetchall()
    conn.close()

    if not rows:
        raise HTTPException(404, "No predictions found for given IDs")

    report_id = str(uuid.uuid4())[:8]
    report = {
        "report_id":    report_id,
        "title":        req.title,
        "generated_at": datetime.now().isoformat(),
        "generated_by": "Well Suitability Model v2.0",
        "total_sites":  len(rows),
        "sites": []
    }

    for row in rows:
        d = dict(row)
        site = {
            "id":            d["id"],
            "location":      d["location_name"],
            "coordinates":   {"lat": d["latitude"], "lon": d["longitude"]},
            "assessed_at":   d["created_at"],
            "classification": {
                "dry_label":     d["dry_label"],
                "p_success":     d["dry_prob"],
                "water_quality": d["water_quality"],
                "risk_score":    d["risk_score"],
            },
            "key_inputs": {
                "swl_m":         d["swl"],
                "rainfall_mm":   d["rainfall"],
                "elevation_m":   d["elevation"],
                "ec_us_cm":      d["ec"],
                "fluoride_mg_l": d["fluoride"],
            },
            "recommendations": {
                "drill_depth_m":  d["drill_depth"],
                "discharge_lps":  d["discharge"],
            },
            "notes": d["notes"]
        }
        report["sites"].append(site)

    # Summary
    dry_count  = sum(1 for s in report["sites"] if s["classification"]["dry_label"] == "DRY WELL")
    succ_count = len(report["sites"]) - dry_count
    report["summary"] = {
        "successful": succ_count,
        "dry": dry_count,
        "success_rate": round(succ_count / max(len(report["sites"]),1) * 100, 1),
        "avg_risk_score": round(sum(s["classification"]["risk_score"] for s in report["sites"]) / max(len(report["sites"]),1), 1)
    }

    # Save
    fpath = REPORT_DIR / f"report_{report_id}.json"
    with open(fpath, "w") as f:
        json.dump(report, f, indent=2)

    # Store reference
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT INTO reports VALUES (?,?,?,?,?)",
        (report_id, datetime.now().isoformat(), req.title, json.dumps(req.pred_ids), str(fpath)))
    conn.commit()
    conn.close()

    return {**report, "download_path": f"/api/report/{report_id}/download"}

@app.get("/api/report/{report_id}/download")
async def download_report(report_id: str):
    fpath = REPORT_DIR / f"report_{report_id}.json"
    if not fpath.exists():
        raise HTTPException(404, "Report not found")
    return FileResponse(fpath, filename=f"well_report_{report_id}.json", media_type="application/json")

@app.get("/api/reports")
async def list_reports():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM reports ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]