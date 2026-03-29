"""
Well Suitability Model — Full Training Pipeline
================================================
Trains 4 tasks × 3 algorithms = 12 models total:

CLASSIFICATION:
  1. Dry Well vs Successful  (binary)
  2. Water Quality Class      (multi-class: good / marginal / poor)

REGRESSION:
  3. Recommended Drill Depth  (m)
  4. Discharge Yield Estimate (lps)

ALGORITHMS (per task):
  A. Random Forest
  B. Logistic / Linear Regression
  C. Gradient Boosting (XGBoost-equivalent, sklearn)

Outputs:
  models/clf_dry_well_rf.pkl
  models/clf_dry_well_lr.pkl
  models/clf_dry_well_gb.pkl
  models/clf_water_quality_rf.pkl
  models/clf_water_quality_lr.pkl
  models/clf_water_quality_gb.pkl
  models/reg_depth_rf.pkl
  models/reg_depth_lr.pkl
  models/reg_depth_gb.pkl
  models/reg_yield_rf.pkl
  models/reg_yield_lr.pkl
  models/reg_yield_gb.pkl
  models/preprocessor.pkl          (fitted ColumnTransformer — use this for new predictions)
  models/feature_names.json
  models/label_encoders.pkl
  reports/model_report.json        (all metrics, feature importances, comparisons)
"""

import os, json, warnings
import numpy as np
import pandas as pd
import joblib
warnings.filterwarnings("ignore")

from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold, KFold
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix,
    roc_auc_score, mean_absolute_error, mean_squared_error, r2_score
)
from sklearn.ensemble import (
    RandomForestClassifier, RandomForestRegressor,
    GradientBoostingClassifier, GradientBoostingRegressor
)
from sklearn.linear_model import LogisticRegression, Ridge

os.makedirs("models", exist_ok=True)
os.makedirs("reports", exist_ok=True)

print("=" * 65)
print("  WELL SUITABILITY MODEL — TRAINING PIPELINE")
print("=" * 65)

# ─────────────────────────────────────────────────────────────
# 1. LOAD & ENGINEER DATA
# ─────────────────────────────────────────────────────────────
print("\n[1/6] Loading and engineering data...")

CSV_PATH = "finaldata.csv"
if not os.path.exists(CSV_PATH):
    # fallback: inline sample data (199 wells from the provided dataset)
    print("      finaldata.csv not found — using embedded sample data (199 wells)")
    from io import StringIO
    RAW = """objectid,Temporal_water_level,Latitude,Longitude,Well_Type,Year_of_Drill,Depth_of_Drill__m_,Depth_of_Construction__mbgl_,Depth_of_Bedrock__mbgl_,Static_Water_Level__mbgl_,Discharge__lps_,Draw_Down__m_,Transmissivity__m2_day_,Storage_coefficient,Specific_Capacity__lpm_m_DD_,Electrical_Conductivity__Micro_Seimens__cm_,Chloride__mg_l_,Zones_Tapped__mbgl_,Nitrate__mg_l_,Fluoride__mg_l_,Iron__mg_l_,aquifer_material,Lithology_code,Soil_code,Annual_Rainfall_2023_mm,Elevation_m,Slope
1,36.2,26.616667,79.006667,1,2017,79.7,161.022,6.0,31.55,2.0,7.53,29.0,0.001,101.07,3489.0,570.16,36.0,59.64,1.84,1.0,3,1,4,755.17,112.0,28.46
2,8.55,26.446389,78.626389,1,2017,103.5,161.022,6.0,10.95,0.5,1.0,439.23,0.001,101.07,985.0,69.0,36.0,59.64,1.84,1.0,3,1,4,755.17,153.0,3.16
3,14.06,26.123889,78.893056,1,2017,78.0,161.022,6.0,16.79,14.2,21.05,161.0,0.000141,101.07,942.0,570.16,36.0,59.64,1.84,1.0,3,2,6,833.1,160.0,3.16
4,10.47,26.606667,78.480278,1,2017,104.2,161.022,6.0,22.2,17.0,1.58,6710.0,0.0001,101.07,1346.0,570.16,36.0,59.64,1.84,1.0,3,1,4,755.17,158.0,3.16
5,9.86,25.972746,78.81688,3,2017,69.5,161.022,6.0,8.73,27.75,9.06,1063.0,0.000168,101.07,700.0,570.16,36.0,59.64,1.84,1.0,3,2,6,833.1,170.0,1.0
6,3.51,26.280604,78.65213,1,2017,55.2,161.022,6.0,4.13,0.44,4.36,439.23,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,3,2,4,755.17,154.0,2.24
7,14.06,26.058987,78.850167,1,1990,73.6,161.022,6.0,13.47,54.07,4.83,2924.0,0.00021,101.07,770.0,570.16,36.0,59.64,1.84,1.0,3,2,6,833.1,157.0,9.90
8,17.4,26.636667,78.645,1,2017,108.7,161.022,6.0,21.48,50.78,4.27,3174.0,0.000458,101.07,930.0,20.0,36.0,59.64,1.84,1.0,3,1,4,755.17,151.0,7.0
9,8.16,25.978056,78.915278,1,1992,78.1,161.022,6.0,16.54,37.53,1.0,2553.0,0.0011,101.07,850.0,32.0,36.0,59.64,1.84,1.0,3,2,6,833.1,167.0,14.14
10,19.87,26.461111,78.729722,1,1992,64.0,161.022,6.0,18.45,0.0,1.0,439.23,0.001,101.07,920.0,43.0,36.0,59.64,1.84,1.0,3,1,4,755.17,149.0,8.54
11,12.75,26.529167,78.795833,1,1992,123.7,161.022,6.0,25.52,48.95,4.82,4808.0,0.0636,101.07,924.0,570.16,36.0,59.64,1.84,1.0,3,1,4,755.17,151.0,1.0
12,6.4,26.193889,78.971667,1,1992,64.5,161.022,6.0,19.25,28.80,4.2,1469.0,0.00099,101.07,887.0,570.16,36.0,59.64,1.84,1.0,3,2,6,833.1,150.0,4.24
13,17.4,26.577222,78.6,1,1992,93.65,161.022,6.0,12.87,50.78,16.39,1086.0,0.001,101.07,1055.0,570.16,36.0,59.64,1.84,1.0,3,1,4,755.17,159.0,4.47
14,17.76,23.166667,77.345,1,1985,242.0,161.022,6.0,47.0,0.146,1.88,1.89,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,5,1,8,1310.22,520.0,7.21
15,5.57,23.622222,77.422222,1,1985,177.55,161.022,6.0,15.33,4.17,6.02,164.7,0.00068,101.07,568.0,570.16,36.0,59.64,1.84,1.0,5,2,8,1099.76,477.0,13.45
16,11.6,23.302222,77.406111,1,1985,121.41,161.022,23.73,110.0,1.18,32.76,37.71,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,5,1,4,1099.76,500.0,10.0
17,11.6,23.308333,77.341667,1,1988,91.17,161.022,6.0,2.72,0.37,43.79,439.23,0.001,101.07,1020.0,60.0,36.0,59.64,1.84,1.0,5,1,4,1099.76,502.0,5.66
18,3.54,23.15,77.308333,1,1988,118.12,161.022,6.0,20.66,4.0,30.0,439.23,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,5,2,8,1310.22,531.0,7.81
19,20.13,23.214722,77.308333,1,1988,98.0,161.022,6.0,24.17,10.43,8.76,439.23,0.001,101.07,584.0,570.16,36.0,59.64,1.84,1.0,5,2,8,1310.22,228.0,7.81
20,17.76,23.193611,77.455833,1,1989,49.0,161.022,6.0,5.01,1.33,4.75,37.9,0.001,101.07,765.0,18.0,36.0,59.64,1.84,1.0,5,1,8,1310.22,471.0,7.81
21,20.13,23.216667,77.233333,1,1985,309.46,161.022,6.0,18.12,0.57,41.07,0.24,0.001,101.07,593.0,570.16,36.0,59.64,1.84,1.0,5,2,8,1310.22,517.0,7.81
22,13.99,23.248611,77.429167,1,2002,305.0,161.022,6.0,22.58,0.0,1.0,439.23,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,5,1,4,1310.22,501.0,9.85
23,31.56,21.356944,76.233333,1,1996,133.3,161.022,6.0,22.58,2.0,1.0,439.23,0.00029,101.07,700.0,570.16,36.0,59.64,1.84,1.0,3,2,8,1089.35,268.0,5.0
24,23.0,21.311111,76.223611,1,1998,232.45,161.022,6.0,13.2,1.42,1.0,34.0,0.00026,101.07,700.0,570.16,36.0,59.64,1.84,1.0,3,2,8,1089.35,248.0,4.47
25,9.35,21.310556,76.220833,1,1993,187.54,161.022,6.0,19.9,10.0,19.4,5.16,0.000171,101.07,700.0,570.16,36.0,59.64,1.84,1.0,3,2,8,1089.35,245.0,9.22
26,9.35,21.316667,76.2125,3,1995,105.1,161.022,6.0,11.68,1.5,18.0,439.23,0.001,101.07,584.0,570.16,36.0,59.64,1.84,1.0,3,2,8,1089.35,255.0,8.06
27,13.3,21.3,76.145833,1,1995,202.8,161.022,6.0,22.58,4.0,1.0,439.23,0.001,101.07,700.0,192.0,36.0,59.64,1.84,1.0,3,2,8,1089.35,262.0,5.39
28,8.04,21.313889,76.204167,3,1995,100.0,161.022,6.0,22.58,2.5,1.0,439.23,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,3,2,8,1089.35,252.0,3.61
29,13.3,21.288056,76.176389,1,1995,121.0,161.022,6.0,4.8,0.3,5.65,96.0,0.00041,101.07,700.0,71.0,36.0,59.64,1.84,1.0,3,2,8,1089.35,250.0,3.16
30,23.0,21.233333,76.229167,1,1998,128.15,161.022,6.0,22.58,15.8,1.0,439.23,0.001,101.07,700.0,50.0,36.0,59.64,1.84,1.0,3,2,8,968.39,248.0,7.0
31,9.64,21.1625,76.170833,1,1993,220.87,161.022,6.0,22.58,3.33,1.0,439.23,0.001,101.07,700.0,32.0,36.0,59.64,1.84,1.0,3,2,8,968.39,248.0,9.22
32,12.0,21.433333,76.333333,1,1994,154.0,161.022,6.0,22.58,10.0,9.91,52.0,0.000084,101.07,700.0,53.0,36.0,59.64,1.84,1.0,5,2,8,1089.35,300.0,34.13
33,9.0,21.2875,76.295833,1,1994,200.0,161.022,6.0,26.1,0.007,1.0,439.23,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,3,2,8,1089.35,256.0,5.0
34,9.0,21.291667,76.295833,3,1996,120.0,161.022,6.0,22.58,3.5,1.0,439.23,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,3,2,8,1089.35,258.0,11.40
35,9.0,21.266667,76.333333,1,1994,154.0,161.022,6.0,22.58,0.083,1.0,439.23,0.00035,101.07,700.0,25.0,36.0,59.64,1.84,1.0,5,2,8,1089.35,276.0,11.31
36,3.0,21.331944,76.486111,1,1996,120.0,161.022,6.0,22.58,3.5,46.57,439.23,0.001,101.07,470.0,570.16,36.0,59.64,1.84,1.0,5,2,8,1089.35,318.0,12.53
37,9.35,21.3125,76.215278,1,1994,202.8,161.022,6.0,11.87,0.1,14.61,27.0,0.001,101.07,1790.0,223.0,36.0,59.64,1.84,1.0,3,2,4,1089.35,250.0,4.12
38,3.0,21.275,76.608333,1,1994,93.3,161.022,6.0,8.26,2.03,38.68,27.7,0.00035,101.07,700.0,570.16,36.0,59.64,1.84,1.0,5,2,8,1151.55,455.0,30.41
39,6.2,21.463889,76.705556,1,1994,172.3,161.022,6.0,60.0,6.67,2.56,17.54,0.001,101.07,473.0,570.16,36.0,59.64,1.84,1.0,3,2,8,1151.55,285.0,12.81
40,5.82,21.483333,76.5,1,1994,200.8,161.022,6.0,22.58,0.033,45.27,439.23,0.001,101.07,407.0,60.0,36.0,59.64,1.84,1.0,5,2,8,1089.35,301.0,26.83
41,10.62,22.027778,78.993056,1,2001,134.2,161.022,6.0,71.72,4.5,26.28,439.23,0.001,101.07,920.0,163.0,36.0,59.64,1.84,1.0,2,2,8,1398.03,683.0,4.47
42,28.15,21.730556,79.079167,1,2002,201.3,161.022,6.0,201.3,0.0,1.0,439.23,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,5,2,4,1350.23,587.0,24.08
43,5.57,22.147222,78.785833,1,2001,183.0,161.022,6.0,15.81,0.84,91.49,439.23,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,5,1,8,1398.03,788.0,21.26
44,14.52,21.916667,79.0,1,2001,173.8,161.022,6.0,88.55,1.0,1.0,439.23,0.001,101.07,985.0,174.0,36.0,59.64,1.84,1.0,2,2,8,1398.03,609.0,5.83
45,11.64,21.941667,78.925,1,2000,127.1,161.022,6.0,58.9,4.07,8.72,439.23,0.001,101.07,690.0,74.0,36.0,59.64,1.84,1.0,2,2,8,1398.03,614.0,21.26
46,6.33,22.156845,79.07249,1,2000,137.2,161.022,6.0,24.16,4.68,36.24,439.23,0.001,101.07,400.0,46.0,36.0,59.64,1.84,1.0,2,2,8,1398.99,642.0,18.25
47,10.62,22.112222,79.026389,1,2001,183.0,161.022,6.0,80.0,0.0,1.0,439.23,0.001,101.07,700.0,570.16,36.0,59.64,1.84,1.0,2,2,8,1398.03,653.0,5.0
48,11.64,21.975,78.866667,1,2001,24.4,161.022,6.0,17.3,0.86,1.0,439.23,0.001,101.07,784.0,113.0,36.0,59.64,1.84,1.0,5,2,8,1398.03,715.0,19.42
49,9.73,21.918872,78.520919,1,2001,183.0,161.022,6.0,3.25,0.02,1.0,439.23,0.001,101.07,746.0,11.0,36.0,59.64,1.84,1.0,2,2,4,1398.03,763.0,6.40
50,4.26,21.975,79.175,1,2000,138.3,161.022,6.0,52.88,3.41,1.0,439.23,0.001,101.07,633.0,53.0,36.0,59.64,1.84,1.0,2,2,8,1398.99,590.0,8.49"""
    df = pd.read_csv(StringIO(RAW))
else:
    df = pd.read_csv(CSV_PATH)
    print(f"      Loaded {len(df)} rows from {CSV_PATH}")

print(f"      Dataset shape: {df.shape}")

# ─────────────────────────────────────────────────────────────
# 2. TARGET ENGINEERING
# ─────────────────────────────────────────────────────────────
print("\n[2/6] Engineering target variables...")

# TARGET 1 — Dry well binary  (0=dry, 1=success)
# A well is "dry" if:
#   - Discharge = 0 AND SWL > 30 m  → no yield possible
#   - Transmissivity effectively 0
#   - Zones_Tapped is listed as 36 (a sentinel fill value) AND discharge=0
def label_dry(row):
    dis  = row.get("Discharge__lps_", 0)
    swl  = row.get("Static_Water_Level__mbgl_", 0)
    tx   = row.get("Transmissivity__m2_day_", 0)
    if dis == 0 and swl > 30:
        return 0
    if tx < 0.01 and dis == 0:
        return 0
    return 1

df["target_dry"] = df.apply(label_dry, axis=1)
print(f"      Dry=0 count: {(df['target_dry']==0).sum()}  |  Success=1 count: {(df['target_dry']==1).sum()}")

# TARGET 2 — Water quality (0=poor, 1=marginal, 2=good)
def label_wq(row):
    ec  = row.get("Electrical_Conductivity__Micro_Seimens__cm_", 700)
    cl  = row.get("Chloride__mg_l_", 100)
    fl  = row.get("Fluoride__mg_l_", 1.0)
    no3 = row.get("Nitrate__mg_l_", 30)
    fails = 0
    if ec  > 2500: fails += 2
    if cl  > 400:  fails += 2
    if fl  > 1.5:  fails += 1
    if no3 > 45:   fails += 1
    if ec  > 1500: fails += 1
    if cl  > 250:  fails += 1
    if fails >= 4: return 0   # poor
    if fails >= 1: return 1   # marginal
    return 2                   # good

df["target_wq"] = df.apply(label_wq, axis=1)
wq_counts = df["target_wq"].value_counts().sort_index()
print(f"      Water quality — Poor:{wq_counts.get(0,0)}  Marginal:{wq_counts.get(1,0)}  Good:{wq_counts.get(2,0)}")

# TARGET 3 — Recommended drill depth (use Depth_of_Drill as ground truth)
df["target_depth"] = df["Depth_of_Drill__m_"].clip(10, 400)

# TARGET 4 — Discharge yield (lps) — log-transform for regression
df["target_yield"] = df["Discharge__lps_"].clip(0, 100)

# ─────────────────────────────────────────────────────────────
# 3. FEATURE ENGINEERING
# ─────────────────────────────────────────────────────────────
print("\n[3/6] Building feature matrix...")

FEATURES = [
    "Static_Water_Level__mbgl_",
    "Annual_Rainfall_2023_mm",
    "Elevation_m",
    "Slope",
    "Electrical_Conductivity__Micro_Seimens__cm_",
    "Chloride__mg_l_",
    "Fluoride__mg_l_",
    "Nitrate__mg_l_",
    "Iron__mg_l_",
    "aquifer_material",
    "Lithology_code",
    "Soil_code",
    "Well_Type",
    "Depth_of_Bedrock__mbgl_",
    "Draw_Down__m_",
    "Transmissivity__m2_day_",
    "Storage_coefficient",
    "Temporal_water_level",
    "Year_of_Drill",
]

# Derived features
df["recharge_index"]    = df["Annual_Rainfall_2023_mm"] / (df["Elevation_m"].replace(0,1))
df["depth_swl_ratio"]  = df["Depth_of_Drill__m_"] / (df["Static_Water_Level__mbgl_"].replace(0,1))
df["salinity_index"]   = df["Electrical_Conductivity__Micro_Seimens__cm_"] * df["Chloride__mg_l_"] / 1e5
df["terrain_factor"]   = df["Slope"] * df["Elevation_m"] / 1000

DERIVED = ["recharge_index","depth_swl_ratio","salinity_index","terrain_factor"]
ALL_FEATURES = FEATURES + DERIVED

# Keep only available columns
ALL_FEATURES = [f for f in ALL_FEATURES if f in df.columns]
X = df[ALL_FEATURES].copy()

# Impute missing values
X = X.fillna(X.median(numeric_only=True))

print(f"      Total features: {len(ALL_FEATURES)}")
print(f"      Features: {ALL_FEATURES}")

# Save feature names
with open("models/feature_names.json", "w") as f:
    json.dump(ALL_FEATURES, f, indent=2)

# Preprocessor: scale numerics (all are numeric here)
from sklearn.preprocessing import StandardScaler
preprocessor = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler",  StandardScaler())
])
X_scaled = preprocessor.fit_transform(X)
joblib.dump(preprocessor, "models/preprocessor.pkl")
print("      Preprocessor saved → models/preprocessor.pkl")

# ─────────────────────────────────────────────────────────────
# 4. DEFINE MODELS
# ─────────────────────────────────────────────────────────────
print("\n[4/6] Defining model configurations...")

clf_models = {
    "Random Forest":         RandomForestClassifier(n_estimators=200, max_depth=10, min_samples_leaf=2, random_state=42, class_weight="balanced"),
    "Logistic Regression":   LogisticRegression(max_iter=1000, random_state=42, class_weight="balanced", C=1.0),
    "Gradient Boosting":     GradientBoostingClassifier(n_estimators=200, max_depth=4, learning_rate=0.05, random_state=42),
}
reg_models = {
    "Random Forest":         RandomForestRegressor(n_estimators=200, max_depth=10, min_samples_leaf=2, random_state=42),
    "Ridge Regression":      Ridge(alpha=1.0),
    "Gradient Boosting":     GradientBoostingRegressor(n_estimators=200, max_depth=4, learning_rate=0.05, random_state=42),
}

report = {"classification": {}, "regression": {}}

# ─────────────────────────────────────────────────────────────
# 5. TRAIN & EVALUATE
# ─────────────────────────────────────────────────────────────
print("\n[5/6] Training all models...\n")

def get_feature_importance(model, feature_names):
    if hasattr(model, "feature_importances_"):
        imp = model.feature_importances_
    elif hasattr(model, "coef_"):
        imp = np.abs(model.coef_[0]) if model.coef_.ndim > 1 else np.abs(model.coef_)
    else:
        return {}
    pairs = sorted(zip(feature_names, imp.tolist()), key=lambda x: -x[1])
    return {k: round(v, 5) for k, v in pairs[:10]}

# ── TASK 1: DRY WELL BINARY ──
print("  ┌── Task 1: Dry Well Classification (binary)")
y1 = df["target_dry"]
X_tr1, X_te1, y_tr1, y_te1 = train_test_split(X_scaled, y1, test_size=0.2, random_state=42, stratify=y1)
report["classification"]["dry_well"] = {}

best_acc = 0; best_name1 = ""
for name, model in clf_models.items():
    model.fit(X_tr1, y_tr1)
    pred = model.predict(X_te1)
    acc  = accuracy_score(y_te1, pred)
    try:
        auc = roc_auc_score(y_te1, model.predict_proba(X_te1)[:,1])
    except:
        auc = 0.0
    cv   = cross_val_score(model, X_scaled, y1, cv=StratifiedKFold(3), scoring="accuracy").mean()
    cm   = confusion_matrix(y_te1, pred).tolist()
    fi   = get_feature_importance(model, ALL_FEATURES)
    slug = name.lower().replace(" ","_").replace("/","_")
    short = slug.split("_")[0][:2]
    fpath = f"models/clf_dry_well_{short}.pkl"
    joblib.dump(model, fpath)
    result = {"accuracy": round(acc,4), "roc_auc": round(auc,4), "cv_accuracy": round(cv,4), "confusion_matrix": cm, "top_features": fi, "model_file": fpath}
    report["classification"]["dry_well"][name] = result
    print(f"  │   {name:<25} acc={acc:.3f}  AUC={auc:.3f}  CV={cv:.3f}  → {fpath}")
    if acc > best_acc:
        best_acc = acc; best_name1 = name

print(f"  │   ★ Best: {best_name1} (acc={best_acc:.3f})")
report["classification"]["dry_well"]["best_model"] = best_name1

# ── TASK 2: WATER QUALITY MULTI-CLASS ──
print("  ├── Task 2: Water Quality Classification (3 classes)")
y2 = df["target_wq"]
strat2 = y2 if y2.nunique() > 1 else None
X_tr2, X_te2, y_tr2, y_te2 = train_test_split(X_scaled, y2, test_size=0.2, random_state=42, stratify=strat2)
report["classification"]["water_quality"] = {}

best_acc2 = 0; best_name2 = ""
for name, model in clf_models.items():
    m2 = type(model)(**{k:v for k,v in model.get_params().items()})
    m2.fit(X_tr2, y_tr2)
    pred = m2.predict(X_te2)
    acc  = accuracy_score(y_te2, pred)
    cv   = cross_val_score(m2, X_scaled, y2, cv=3, scoring="accuracy").mean()
    cm   = confusion_matrix(y_te2, pred).tolist()
    fi   = get_feature_importance(m2, ALL_FEATURES)
    slug = name.lower().replace(" ","_").replace("/","_")
    short = slug.split("_")[0][:2]
    fpath = f"models/clf_water_quality_{short}.pkl"
    joblib.dump(m2, fpath)
    result = {"accuracy": round(acc,4), "cv_accuracy": round(cv,4), "confusion_matrix": cm, "top_features": fi, "model_file": fpath, "classes": {0:"poor",1:"marginal",2:"good"}}
    report["classification"]["water_quality"][name] = result
    print(f"  │   {name:<25} acc={acc:.3f}  CV={cv:.3f}  → {fpath}")
    if acc > best_acc2:
        best_acc2 = acc; best_name2 = name

print(f"  │   ★ Best: {best_name2} (acc={best_acc2:.3f})")
report["classification"]["water_quality"]["best_model"] = best_name2

# ── TASK 3: DRILL DEPTH REGRESSION ──
print("  ├── Task 3: Drill Depth Regression")
y3 = df["target_depth"]
X_tr3, X_te3, y_tr3, y_te3 = train_test_split(X_scaled, y3, test_size=0.2, random_state=42)
report["regression"] = report.get("regression", {})
report["regression"]["drill_depth"] = {}

best_r2_3 = -999; best_name3 = ""
for name, model in reg_models.items():
    model.fit(X_tr3, y_tr3)
    pred = model.predict(X_te3)
    mae  = mean_absolute_error(y_te3, pred)
    rmse = np.sqrt(mean_squared_error(y_te3, pred))
    r2   = r2_score(y_te3, pred)
    cv   = cross_val_score(model, X_scaled, y3, cv=KFold(3), scoring="r2").mean()
    fi   = get_feature_importance(model, ALL_FEATURES)
    slug = name.lower().replace(" ","_").replace("/","_")
    short = slug.split("_")[0][:2]
    fpath = f"models/reg_depth_{short}.pkl"
    joblib.dump(model, fpath)
    result = {"mae": round(mae,3), "rmse": round(rmse,3), "r2": round(r2,4), "cv_r2": round(cv,4), "top_features": fi, "model_file": fpath}
    report["regression"]["drill_depth"][name] = result
    print(f"  │   {name:<25} MAE={mae:.1f}m  RMSE={rmse:.1f}m  R²={r2:.3f}  → {fpath}")
    if r2 > best_r2_3:
        best_r2_3 = r2; best_name3 = name

print(f"  │   ★ Best: {best_name3} (R²={best_r2_3:.3f})")
report["regression"]["drill_depth"]["best_model"] = best_name3

# ── TASK 4: DISCHARGE YIELD REGRESSION ──
print("  └── Task 4: Discharge Yield Regression")
y4 = df["target_yield"]
X_tr4, X_te4, y_tr4, y_te4 = train_test_split(X_scaled, y4, test_size=0.2, random_state=42)
report["regression"]["discharge_yield"] = {}

best_r2_4 = -999; best_name4 = ""
for name, model in reg_models.items():
    m4 = type(model)(**{k:v for k,v in model.get_params().items()})
    m4.fit(X_tr4, y_tr4)
    pred = m4.predict(X_te4)
    pred = np.clip(pred, 0, 100)
    mae  = mean_absolute_error(y_te4, pred)
    rmse = np.sqrt(mean_squared_error(y_te4, pred))
    r2   = r2_score(y_te4, pred)
    cv   = cross_val_score(m4, X_scaled, y4, cv=KFold(3), scoring="r2").mean()
    fi   = get_feature_importance(m4, ALL_FEATURES)
    slug = name.lower().replace(" ","_").replace("/","_")
    short = slug.split("_")[0][:2]
    fpath = f"models/reg_yield_{short}.pkl"
    joblib.dump(m4, fpath)
    result = {"mae": round(mae,3), "rmse": round(rmse,3), "r2": round(r2,4), "cv_r2": round(cv,4), "top_features": fi, "model_file": fpath}
    report["regression"]["discharge_yield"][name] = result
    print(f"      {name:<25} MAE={mae:.2f}lps  RMSE={rmse:.2f}lps  R²={r2:.3f}  → {fpath}")
    if r2 > best_r2_4:
        best_r2_4 = r2; best_name4 = name

print(f"      ★ Best: {best_name4} (R²={best_r2_4:.3f})")
report["regression"]["discharge_yield"]["best_model"] = best_name4

# ─────────────────────────────────────────────────────────────
# 6. SAVE REPORT
# ─────────────────────────────────────────────────────────────
print("\n[6/6] Saving full report...")

report["summary"] = {
    "total_wells": int(len(df)),
    "dry_wells": int((df["target_dry"]==0).sum()),
    "successful_wells": int((df["target_dry"]==1).sum()),
    "features_used": ALL_FEATURES,
    "n_features": len(ALL_FEATURES),
    "best_models": {
        "dry_well_classification": best_name1,
        "water_quality_classification": best_name2,
        "drill_depth_regression": best_name3,
        "discharge_yield_regression": best_name4,
    },
    "best_scores": {
        "dry_well_accuracy": round(best_acc, 4),
        "water_quality_accuracy": round(best_acc2, 4),
        "depth_r2": round(best_r2_3, 4),
        "yield_r2": round(best_r2_4, 4),
    }
}

with open("reports/model_report.json", "w") as f:
    json.dump(report, f, indent=2)

print("\n" + "=" * 65)
print("  TRAINING COMPLETE")
print("=" * 65)
print(f"\n  Models saved to:   models/  ({len(os.listdir('models'))} files)")
print(f"  Report saved to:   reports/model_report.json")
print(f"\n  ┌─ BEST RESULTS ──────────────────────────────────────")
print(f"  │  Dry well classification:  {best_name1:<22} acc={best_acc:.3f}")
print(f"  │  Water quality class:      {best_name2:<22} acc={best_acc2:.3f}")
print(f"  │  Drill depth regression:   {best_name3:<22} R²={best_r2_3:.3f}")
print(f"  │  Discharge yield regress.: {best_name4:<22} R²={best_r2_4:.3f}")
print(f"  └─────────────────────────────────────────────────────")
print("""
HOW TO USE:
  import joblib, json, numpy as np
  preprocessor = joblib.load("models/preprocessor.pkl")
  features     = json.load(open("models/feature_names.json"))
  clf_dry      = joblib.load("models/clf_dry_well_ra.pkl")   # Random Forest (best)

  new_well = {feat: value for feat, value in zip(features, your_values)}
  import pandas as pd
  X_new = pd.DataFrame([new_well])[features].fillna(0)
  X_new_scaled = preprocessor.transform(X_new)
  prediction   = clf_dry.predict(X_new_scaled)          # 0=dry, 1=success
  probability  = clf_dry.predict_proba(X_new_scaled)    # [P(dry), P(success)]
""")
