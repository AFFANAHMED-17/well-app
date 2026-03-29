# Well Suitability Model — Full Stack Application
## React + FastAPI + SQLite + Open-Meteo + Open-Elevation

---

## PROJECT STRUCTURE

```
well-app/
├── backend/
│   ├── main.py              ← FastAPI application (all routes)
│   ├── requirements.txt     ← Python dependencies
│   ├── models/              ← Copy your trained .pkl files here
│   │   ├── preprocessor.pkl
│   │   ├── clf_dry_well_ra.pkl
│   │   ├── clf_dry_well_gr.pkl
│   │   ├── clf_dry_well_lo.pkl
│   │   ├── clf_water_quality_ra.pkl
│   │   ├── clf_water_quality_gr.pkl
│   │   ├── reg_depth_ra.pkl
│   │   ├── reg_depth_gr.pkl
│   │   ├── reg_yield_ra.pkl
│   │   ├── reg_yield_gr.pkl
│   │   └── feature_names.json
│   ├── well_activity.db     ← Auto-created SQLite database
│   └── reports/             ← Generated reports stored here
│
└── frontend/
    ├── package.json
    ├── public/index.html
    └── src/
        ├── App.js
        ├── index.js
        ├── index.css
        ├── utils/api.js
        ├── store/index.js
        ├── components/Shared.jsx
        └── pages/
            ├── Dashboard.jsx    ← Overview + stats + recent assessments
            ├── Predict.jsx      ← Map click + real-time API + ML prediction
            ├── History.jsx      ← SQLite history + detail view + report selection
            ├── Reports.jsx      ← Generated reports + download
            └── Analytics.jsx   ← Charts: SWL dist, risk, aquifer, scatter
```

---

## SETUP — STEP BY STEP

### 1. Copy your trained models

```bash
cp path/to/your/models/*.pkl well-app/backend/models/
cp path/to/your/models/feature_names.json well-app/backend/models/
```

### 2. Backend setup

```bash
cd well-app/backend
pip install -r requirements.txt

# Start FastAPI server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

API docs available at: http://localhost:8000/docs

### 3. Frontend setup

```bash
cd well-app/frontend
npm install
npm start
```

App opens at: http://localhost:3000

---

## API ENDPOINTS

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Health check + model status |
| GET | /api/location-info?lat=&lon= | Fetch elevation, rainfall, geocode |
| POST | /api/predict | Full prediction (ML + real-time + store) |
| GET | /api/history | All past predictions (SQLite) |
| GET | /api/history/{id} | Single prediction detail |
| DELETE | /api/history/{id} | Delete a prediction |
| GET | /api/stats | Dashboard statistics |
| POST | /api/report | Generate report from selected IDs |
| GET | /api/report/{id}/download | Download report JSON |
| GET | /api/reports | List all reports |

---

## REAL-TIME DATA SOURCES (Free, No API Key Required)

| Source | Data | URL |
|--------|------|-----|
| Open-Meteo | Annual rainfall, temperature, soil moisture | api.open-meteo.com |
| Open-Elevation | Elevation (m), slope (°) | api.open-elevation.com |
| Nominatim | Reverse geocoding (location name) | nominatim.openstreetmap.org |

---

## ML MODELS (trained on your finaldata.csv — 6836 wells)

| Task | Best Model | Score |
|------|-----------|-------|
| Dry well classification | Gradient Boosting | acc=0.983, AUC=0.992 |
| Water quality (3-class) | Gradient Boosting | acc=0.999 |
| Drill depth regression | Gradient Boosting | R²=0.981 |
| Discharge yield regression | Random Forest | R²=0.646 |

Ensemble: depth and yield are averaged across GB + RF for robustness.

---

## FEATURES (23 total)

Raw: SWL, Rainfall, Elevation, Slope, EC, Chloride, Fluoride, Nitrate, Iron,
     aquifer_material, Lithology_code, Soil_code, Well_Type, Bedrock_depth,
     Draw_Down, Transmissivity, Storage_coefficient, Temporal_water_level,
     Year_of_Drill

Derived: recharge_index, depth_swl_ratio, salinity_index, terrain_factor

---

## PAGES

- **Dashboard** — overview metrics, success/dry split chart, water quality pie, recent table
- **Predict** — interactive Leaflet map, parameter sliders, real-time API fetch, verdict card, model comparison, drilling recommendation
- **History** — full SQLite table, row click for detail, checkbox select for report generation, delete
- **Reports** — list of generated reports, JSON download
- **Analytics** — SWL distribution bar, risk score bar, aquifer pie, model radar, SWL vs depth scatter

---

## ENVIRONMENT VARIABLES (optional)

Create `frontend/.env`:
```
REACT_APP_API_URL=http://localhost:8000
```

---

## PRODUCTION DEPLOYMENT

```bash
# Build React
cd frontend && npm run build

# Serve with uvicorn (add static file serving in main.py)
cd backend && uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```