from pathlib import Path

import pandas as pd
import streamlit as st

from src.config import FE_PROCESSED, IG_CLEANED, ML_DATASET
from src.database import load_posts_from_db, sync_dataframe_to_db


@st.cache_data(show_spinner=False)
def load_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


def prepare_insight_df(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["DATETIME"] = pd.to_datetime(out["DATETIME"], utc=True, errors="coerce")
    out["post_date"] = out["DATETIME"].dt.date
    out["post_month"] = out["DATETIME"].dt.to_period("M").astype(str)
    numeric_cols = [
        "FOLLOWERS", "VIEWS", "LIKES", "COMMENTS", "REPOSTS", "SHARES",
        "SAVED", "ENGAGEMENT", "ACCOUNT REACHED", "ER", "ERR",
    ]
    for col in numeric_cols:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)
    return out.sort_values("DATETIME")


@st.cache_data(show_spinner=False)
def get_main_dataset(use_db: bool = True) -> pd.DataFrame:
    if use_db:
        db_df = load_posts_from_db()
        if not db_df.empty:
            return prepare_insight_df(db_df)
    if IG_CLEANED.exists():
        return prepare_insight_df(load_csv(IG_CLEANED))
    return pd.DataFrame()


@st.cache_data(show_spinner=False)
def get_fe_dataset() -> pd.DataFrame:
    if FE_PROCESSED.exists():
        return load_csv(FE_PROCESSED)
    return pd.DataFrame()


@st.cache_data(show_spinner=False)
def get_ml_dataset() -> pd.DataFrame:
    if ML_DATASET.exists():
        return load_csv(ML_DATASET)
    return pd.DataFrame()


def sync_csv_to_sqlite(df: pd.DataFrame, uploaded_by: int | None = None) -> int:
    sync_dataframe_to_db(df, uploaded_by=uploaded_by, source="upload")
    get_main_dataset.clear()
    return len(df)
