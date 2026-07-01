from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier, XGBRegressor

from src.config import IG_CLEANED, MODEL_DIR
from src.data_loader import get_fe_dataset, get_ml_dataset, load_csv


FEATURE_COLS_REG = [
    "CONTENT_TYPE_IDX", "KEYWORD_IDX", "HASTAGS_IDX",
    "MONTH", "DAY_OF_WEEK", "HOUR", "IS_WEEKEND", "FOLLOWERS_SCALED",
]
TARGET_ER = "ER"
TARGET_ERR = "ERR"

FE_FEATURES = [
    "MEDIA TYPE", "CONTENT TYPE", "TIME_CATEGORY",
    "MONTH", "HOUR", "DAY_OF_WEEK", "IS_WEEKEND", "HASTAG_COUNT", "KEYWORD_LENGTH",
]
FE_TARGET = "ER_TARGET"


def _encode_fe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    encoders = {}
    out = df.copy()
    for col in ["MEDIA TYPE", "CONTENT TYPE", "TIME_CATEGORY"]:
        le = LabelEncoder()
        out[col + "_enc"] = le.fit_transform(out[col].astype(str))
        encoders[col] = le
    return out, encoders


@st.cache_resource(show_spinner="Melatih model ML...")
def train_models() -> dict:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    models = {"ready": False}

    ml_df = get_ml_dataset()
    if not ml_df.empty:
        X = ml_df[FEATURE_COLS_REG].astype(float)
        y_er = ml_df[TARGET_ER].astype(float)
        y_err = ml_df[TARGET_ERR].astype(float)
        X_train, X_test, y_train, y_test = train_test_split(X, y_er, test_size=0.2, random_state=42)

        rf_reg = RandomForestRegressor(n_estimators=120, random_state=42, max_depth=12)
        rf_reg.fit(X_train, y_train)
        pred = rf_reg.predict(X_test)
        models["rf_er"] = rf_reg
        models["rf_er_mae"] = mean_absolute_error(y_test, pred)
        models["rf_er_r2"] = r2_score(y_test, pred)

        xgb_reg = XGBRegressor(n_estimators=120, max_depth=6, learning_rate=0.08, random_state=42)
        xgb_reg.fit(X_train, y_train)
        pred_xgb = xgb_reg.predict(X_test)
        models["xgb_er"] = xgb_reg
        models["xgb_er_mae"] = mean_absolute_error(y_test, pred_xgb)
        models["xgb_er_r2"] = r2_score(y_test, pred_xgb)

        joblib.dump(rf_reg, MODEL_DIR / "rf_er.joblib")
        joblib.dump(xgb_reg, MODEL_DIR / "xgb_er.joblib")
        models["feature_cols_reg"] = FEATURE_COLS_REG
        models["ml_sample"] = ml_df

    fe_df = get_fe_dataset()
    if not fe_df.empty:
        encoded, encoders = _encode_fe(fe_df)
        feat_cols = [c + "_enc" for c in ["MEDIA TYPE", "CONTENT TYPE", "TIME_CATEGORY"]] + [
            "MONTH", "HOUR", "DAY_OF_WEEK", "IS_WEEKEND", "HASTAG_COUNT", "KEYWORD_LENGTH"
        ]
        X = encoded[feat_cols].astype(float)
        y = encoded[FE_TARGET].astype(str)
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

        rf_clf = RandomForestClassifier(n_estimators=120, random_state=42, max_depth=10)
        rf_clf.fit(X_train, y_train)
        acc = accuracy_score(y_test, rf_clf.predict(X_test))
        models["rf_class"] = rf_clf
        models["rf_class_acc"] = acc
        models["fe_encoders"] = encoders
        models["fe_feature_cols"] = feat_cols
        models["fe_classes"] = list(rf_clf.classes_)
        joblib.dump({"model": rf_clf, "encoders": encoders, "features": feat_cols}, MODEL_DIR / "rf_class.joblib")

    models["mappings"] = _build_ml_mappings(ml_df if not ml_df.empty else pd.DataFrame())
    models["ready"] = "rf_er" in models or "rf_class" in models
    return models


def _build_ml_mappings(ml_df: pd.DataFrame) -> dict:
    mappings = {
        "content_type_idx": {},
        "keyword_idx_by_content": {},
        "hashtags_idx_by_count": {},
        "followers_scaled_median": 0.0,
    }
    if ml_df is None or ml_df.empty:
        return mappings

    mappings["followers_scaled_median"] = float(ml_df["FOLLOWERS_SCALED"].median())

    if IG_CLEANED.exists():
        ig = load_csv(IG_CLEANED)
        if len(ig) == len(ml_df):
            merged = ig.copy()
            merged["CONTENT_TYPE_IDX"] = ml_df["CONTENT_TYPE_IDX"].values
            merged["KEYWORD_IDX"] = ml_df["KEYWORD_IDX"].values
            merged["HASTAGS_IDX"] = ml_df["HASTAGS_IDX"].values
            mappings["content_type_idx"] = (
                merged.groupby("CONTENT TYPE")["CONTENT_TYPE_IDX"].median().astype(int).to_dict()
            )
            mappings["keyword_idx_by_content"] = (
                merged.groupby("CONTENT TYPE")["KEYWORD_IDX"].median().astype(int).to_dict()
            )
            if "HASTAGS" in merged.columns:
                merged["tag_count"] = merged["HASTAGS"].astype(str).apply(
                    lambda x: len([t for t in x.split(",") if "#" in t.lower()])
                )
                mappings["hashtags_idx_by_count"] = (
                    merged.groupby("tag_count")["HASTAGS_IDX"].median().astype(int).to_dict()
                )
    return mappings


def predict_from_simple_inputs(
    models: dict,
    *,
    content_type: str,
    media_type: str,
    time_category: str,
    month: int,
    day_of_week: int,
    hour: int,
    is_weekend: int,
    hashtag_count: int,
    keyword_length: int,
    model_name: str = "Random Forest",
) -> dict:
    maps = models.get("mappings", {})
    ct_map = maps.get("content_type_idx", {})
    content_idx = int(ct_map.get(content_type, list(ct_map.values())[0] if ct_map else 5))

    kw_map = maps.get("keyword_idx_by_content", {})
    keyword_idx = int(kw_map.get(content_type, int(np.median(list(kw_map.values())) if kw_map else 100)))

    ht_map = maps.get("hashtags_idx_by_count", {})
    nearest = min(ht_map.keys(), key=lambda k: abs(int(k) - hashtag_count), default=None) if ht_map else None
    hashtags_idx = int(ht_map[nearest]) if nearest is not None else 50

    followers_scaled = float(maps.get("followers_scaled_median", 0.0))

    reg_pred = predict_engagement(
        models,
        content_idx,
        keyword_idx,
        hashtags_idx,
        month,
        day_of_week,
        hour,
        is_weekend,
        followers_scaled,
        model_name,
    )
    cls_pred = predict_er_class(
        models,
        media_type,
        content_type,
        time_category,
        month,
        hour,
        day_of_week,
        is_weekend,
        hashtag_count,
        keyword_length,
    )
    return {**reg_pred, "classification": cls_pred}


def predict_engagement(
    models: dict,
    content_type_idx: int,
    keyword_idx: int,
    hashtags_idx: int,
    month: int,
    day_of_week: int,
    hour: int,
    is_weekend: int,
    followers_scaled: float,
    model_name: str = "Random Forest",
) -> dict:
    if not models.get("ready") or "rf_er" not in models:
        return {"er": None, "err": None, "level": None}

    row = np.array([[
        content_type_idx, keyword_idx, hashtags_idx,
        month, day_of_week, hour, is_weekend, followers_scaled,
    ]])
    reg = models["rf_er"] if model_name == "Random Forest" else models.get("xgb_er", models["rf_er"])
    er_pred = float(reg.predict(row)[0])

    ml_df = models.get("ml_sample")
    err_pred = er_pred * 7.5
    if ml_df is not None and not ml_df.empty:
        ratio = (ml_df["ERR"] / ml_df["ER"].replace(0, np.nan)).median()
        if not np.isnan(ratio):
            err_pred = er_pred * ratio

    level = "High" if er_pred >= 0.6 else ("Medium" if er_pred >= 0.35 else "Low")
    return {"er": round(er_pred, 2), "err": round(err_pred, 2), "level": level}


def predict_er_class(
    models: dict,
    media_type: str,
    content_type: str,
    time_category: str,
    month: int,
    hour: int,
    day_of_week: int,
    is_weekend: int,
    hashtag_count: int,
    keyword_length: int,
) -> dict:
    if "rf_class" not in models:
        return {"label": None, "proba": {}}

    encoders = models["fe_encoders"]
    row = {}
    for col, val in [
        ("MEDIA TYPE", media_type),
        ("CONTENT TYPE", content_type),
        ("TIME_CATEGORY", time_category),
    ]:
        le = encoders[col]
        val_str = str(val)
        if val_str not in le.classes_:
            val_str = le.classes_[0]
        row[col + "_enc"] = le.transform([val_str])[0]

    row.update({
        "MONTH": month,
        "HOUR": hour,
        "DAY_OF_WEEK": day_of_week,
        "IS_WEEKEND": is_weekend,
        "HASTAG_COUNT": hashtag_count,
        "KEYWORD_LENGTH": keyword_length,
    })
    X = np.array([[row[c] for c in models["fe_feature_cols"]]])
    clf = models["rf_class"]
    pred = clf.predict(X)[0]
    proba = dict(zip(clf.classes_, clf.predict_proba(X)[0]))
    return {"label": pred, "proba": {k: round(float(v), 3) for k, v in proba.items()}}


def feature_importance_chart(models: dict, model_name: str = "Random Forest") -> pd.DataFrame | None:
    reg = models.get("rf_er") if model_name == "Random Forest" else models.get("xgb_er")
    if reg is None:
        return None
    imp = pd.DataFrame({
        "feature": models["feature_cols_reg"],
        "importance": reg.feature_importances_,
    }).sort_values("importance", ascending=False)
    return imp
