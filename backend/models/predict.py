"""
Well Suitability Model — Prediction Script
==========================================
Load trained models and predict for new wells or a CSV file.

Usage:
    # Single well prediction
    python predict.py

    # Batch prediction from CSV
    python predict.py --csv your_wells.csv --output predictions.csv
"""

import joblib, json, argparse
import numpy as np
import pandas as pd
import os

# ── Load models & preprocessor ──────────────────────────────
BASE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = BASE

preprocessor    = joblib.load(os.path.join(MODEL_DIR, "preprocessor.pkl"))
feature_names   = json.load(open(os.path.join(MODEL_DIR, "feature_names.json")))

# Best models (Random Forest for classification, GB for yield)
clf_dry         = joblib.load(os.path.join(MODEL_DIR, "clf_dry_well_ra.pkl"))
clf_wq          = joblib.load(os.path.join(MODEL_DIR, "clf_water_quality_ra.pkl"))
reg_depth       = joblib.load(os.path.join(MODEL_DIR, "reg_depth_ra.pkl"))
reg_yield       = joblib.load(os.path.join(MODEL_DIR, "reg_yield_gr.pkl"))

WQ_LABELS = {0: "Poor", 1: "Marginal", 2: "Good"}
DRY_LABELS = {0: "DRY WELL", 1: "Successful"}

def add_derived(df):
    """Add the same derived features used during training."""
    df["recharge_index"]   = df["Annual_Rainfall_2023_mm"] / df["Elevation_m"].replace(0, 1)
    df["depth_swl_ratio"]  = df.get("Depth_of_Drill__m_", pd.Series([150]*len(df))) / df["Static_Water_Level__mbgl_"].replace(0, 1)
    df["salinity_index"]   = df["Electrical_Conductivity__Micro_Seimens__cm_"] * df["Chloride__mg_l_"] / 1e5
    df["terrain_factor"]   = df["Slope"] * df["Elevation_m"] / 1000
    return df

def predict_well(well_dict: dict) -> dict:
    """
    Predict all four targets for a single well.

    Parameters
    ----------
    well_dict : dict  — keys must match feature_names
    
    Returns
    -------
    dict with keys: dry_label, dry_probability, water_quality,
                    wq_probability, drill_depth_m, discharge_lps
    """
    df_row = pd.DataFrame([well_dict])
    df_row = add_derived(df_row)

    # Fill missing features with 0
    for f in feature_names:
        if f not in df_row.columns:
            df_row[f] = 0

    X = df_row[feature_names].fillna(0)
    X_scaled = preprocessor.transform(X)

    dry_pred   = int(clf_dry.predict(X_scaled)[0])
    dry_proba  = clf_dry.predict_proba(X_scaled)[0].tolist()
    wq_pred    = int(clf_wq.predict(X_scaled)[0])
    wq_proba   = clf_wq.predict_proba(X_scaled)[0].tolist()
    depth_pred = float(np.clip(reg_depth.predict(X_scaled)[0], 10, 400))
    yield_pred = float(np.clip(reg_yield.predict(X_scaled)[0], 0, 100))

    return {
        "dry_label":        DRY_LABELS[dry_pred],
        "dry_code":         dry_pred,
        "p_dry":            round(dry_proba[0], 4),
        "p_success":        round(dry_proba[1], 4),
        "water_quality":    WQ_LABELS[wq_pred],
        "wq_code":          wq_pred,
        "p_wq_poor":        round(wq_proba[0], 4),
        "p_wq_marginal":    round(wq_proba[1], 4),
        "p_wq_good":        round(wq_proba[2], 4) if len(wq_proba) > 2 else 0.0,
        "drill_depth_m":    round(depth_pred, 1),
        "discharge_lps":    round(yield_pred, 2),
    }

def predict_batch(csv_path: str, output_path: str = "predictions.csv"):
    """Predict for all wells in a CSV file."""
    df = pd.read_csv(csv_path)
    print(f"Loaded {len(df)} wells from {csv_path}")
    df = add_derived(df)

    for f in feature_names:
        if f not in df.columns:
            df[f] = 0

    X = df[feature_names].fillna(0)
    X_scaled = preprocessor.transform(X)

    df["pred_dry_label"]    = [DRY_LABELS[v] for v in clf_dry.predict(X_scaled)]
    df["pred_p_dry"]        = clf_dry.predict_proba(X_scaled)[:, 0].round(4)
    df["pred_p_success"]    = clf_dry.predict_proba(X_scaled)[:, 1].round(4)
    wq_preds                = clf_wq.predict(X_scaled)
    df["pred_water_quality"]= [WQ_LABELS[v] for v in wq_preds]
    df["pred_drill_depth_m"]= np.clip(reg_depth.predict(X_scaled), 10, 400).round(1)
    df["pred_discharge_lps"]= np.clip(reg_yield.predict(X_scaled), 0, 100).round(2)

    df.to_csv(output_path, index=False)
    print(f"Predictions saved → {output_path}")
    print("\nSummary:")
    print(df["pred_dry_label"].value_counts().to_string())
    print(df["pred_water_quality"].value_counts().to_string())
    return df

# ── CLI + demo ───────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Well Suitability Predictor")
    parser.add_argument("--csv",    type=str, help="Input CSV of wells to predict")
    parser.add_argument("--output", type=str, default="predictions.csv")
    args = parser.parse_args()

    if args.csv:
        predict_batch(args.csv, args.output)
    else:
        # ── Demo: single well prediction ──
        print("=" * 55)
        print("  WELL SUITABILITY PREDICTOR — Single Well Demo")
        print("=" * 55)

        demo_well = {
            "Static_Water_Level__mbgl_":                    15.0,
            "Annual_Rainfall_2023_mm":                    1200.0,
            "Elevation_m":                                 400.0,
            "Slope":                                         5.0,
            "Electrical_Conductivity__Micro_Seimens__cm_":  700.0,
            "Chloride__mg_l_":                             100.0,
            "Fluoride__mg_l_":                               1.0,
            "Nitrate__mg_l_":                               30.0,
            "Iron__mg_l_":                                   0.3,
            "aquifer_material":                              3,
            "Lithology_code":                                1,
            "Soil_code":                                     4,
            "Well_Type":                                     1,
            "Depth_of_Bedrock__mbgl_":                       6.0,
            "Draw_Down__m_":                                 5.0,
            "Transmissivity__m2_day_":                     439.0,
            "Storage_coefficient":                         0.001,
            "Temporal_water_level":                         12.0,
            "Year_of_Drill":                              2017,
            "Depth_of_Drill__m_":                          150.0,
        }

        result = predict_well(demo_well)

        print(f"\n  Input well summary:")
        print(f"    SWL={demo_well['Static_Water_Level__mbgl_']} m | Rain={demo_well['Annual_Rainfall_2023_mm']} mm")
        print(f"    EC={demo_well['Electrical_Conductivity__Micro_Seimens__cm_']} µS/cm | Aquifer={demo_well['aquifer_material']}")

        print(f"\n  ┌─ PREDICTIONS ─────────────────────────────────")
        print(f"  │  Dry Well?        {result['dry_label']}")
        print(f"  │  P(success)       {result['p_success']:.1%}")
        print(f"  │  P(dry)           {result['p_dry']:.1%}")
        print(f"  │  Water quality    {result['water_quality']}")
        print(f"  │  Drill depth      {result['drill_depth_m']} m (recommended)")
        print(f"  │  Discharge est.   {result['discharge_lps']} lps")
        print(f"  └───────────────────────────────────────────────")

        print("\n  To predict your CSV:\n  python predict.py --csv finaldata.csv --output results.csv")
