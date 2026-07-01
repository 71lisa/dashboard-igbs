"""
AI-Powered Instagram Analytics Dashboard
Streamlit — monitoring, analytics, ML prediction & recommendations
"""

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.analytics import (
    content_distribution_chart,
    content_performance_chart,
    engagement_trend_chart,
    filter_dataframe,
    hashtag_chart,
    hashtag_engagement,
    hashtag_frequency,
    likes_comments_chart,
    media_type_chart,
    overview_metrics,
    posting_by_day_chart,
    posting_by_hour_chart,
    posting_time_heatmap,
    time_category_chart,
)
from src.chart_insights import (
    content_distribution_insight,
    content_performance_insight,
    engagement_trend_insight,
    hashtag_er_insight,
    hashtag_freq_insight,
    likes_comments_insight,
    media_type_insight,
    posting_day_insight,
    posting_heatmap_insight,
    posting_hour_insight,
    scatter_insight,
    time_category_insight,
)
from src.app_state import get_persisted_page, init_app_state, persist_page
from src.data_loader import get_fe_dataset, get_main_dataset, get_ml_dataset, load_csv, prepare_insight_df, sync_csv_to_sqlite
from src.database import (
    add_post,
    create_prediction_log,
    create_report_log,
    delete_post,
    get_connection,
    init_db,
    list_predictions,
    list_posts,
    list_reports,
    list_sentiment_history,
    save_sentiment_results,
    update_post,
)
from src.export_reports import to_csv_bytes, to_excel_bytes
from src.ml_engine import feature_importance_chart, predict_from_simple_inputs, train_models
from src.pages_auth import render_auth
from src.pages_profile import render_profile
from src.recommendations import generate_recommendations
from src.sentiment import analyze_comments, sentiment_summary
from src.session_manager import clear_login, restore_login
from src.ui_components import clearable_text_area, inject_global_css, show_chart

from src.config import DAY_NAMES, IG_CLEANED

st.set_page_config(
    page_title="Instagram Analytics Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_css()


@st.cache_resource
def _init_database():
    conn = get_connection()
    init_db(conn)
    conn.close()


@st.cache_resource
def _load_ml():
    return train_models()


def sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.markdown("### Filter Data")
    if df.empty:
        return df
    min_d = df["DATETIME"].min().date()
    max_d = df["DATETIME"].max().date()

    date_range = st.sidebar.date_input(
        "Rentang tanggal",
        value=(min_d, max_d),
        min_value=min_d,
        max_value=max_d,
        key="sidebar_date_range",
    )

    if isinstance(date_range, tuple):
        if len(date_range) == 2:
            dr = date_range
        elif len(date_range) == 1:
            dr = (date_range[0], date_range[0])
        else:
            dr = (min_d, max_d)
    else:
        dr = (date_range, date_range)

    media_opts = sorted(df["MEDIA TYPE"].dropna().unique())
    media_sel = st.sidebar.multiselect("Media type", media_opts, default=media_opts, key="filter_media")
    content_opts = sorted(df["CONTENT TYPE"].dropna().unique())
    content_sel = st.sidebar.multiselect("Content type", content_opts, default=content_opts, key="filter_content")

    filtered = filter_dataframe(df, date_range=dr, media_types=media_sel, content_types=content_sel)
    st.sidebar.caption(f"Filter aktif: **{len(filtered)}** / {len(df)} posting")
    return filtered


def render_overview(df: pd.DataFrame):
    st.markdown('<p class="main-header">Executive Summary</p>', unsafe_allow_html=True)
    st.markdown(
        f'<p class="sub-header">Ringkasan performa akun Instagram Bank Sumut — {len(df)} posting (data terfilter)</p>',
        unsafe_allow_html=True,
    )

    m = overview_metrics(df)
    if not m:
        st.warning("Data tidak tersedia.")
        return

    ordered = df.sort_values("DATETIME")
    if len(ordered) >= 2:
        mid = max(2, len(ordered) // 2)
        first_half = ordered.iloc[:mid]
        second_half = ordered.iloc[mid:]
        first_er = first_half["ER"].mean()
        second_er = second_half["ER"].mean()
        er_change = ((second_er - first_er) / first_er * 100) if first_er else 0.0
    else:
        er_change = 0.0

    best_content = ordered.groupby("CONTENT TYPE")["ER"].mean().idxmax()
    best_media = ordered.groupby("MEDIA TYPE")["ER"].mean().idxmax()
    best_hour = int(ordered.groupby("HOUR")["ER"].mean().idxmax())
    best_day = DAY_NAMES[int(ordered.groupby("DAY_OF_WEEK")["ER"].mean().idxmax())] if int(ordered.groupby("DAY_OF_WEEK")["ER"].mean().idxmax()) < len(DAY_NAMES) else str(ordered.groupby("DAY_OF_WEEK")["ER"].mean().idxmax())
    top_post = ordered.nlargest(1, "ENGAGEMENT").iloc[0]

    st.markdown(
        "<div class='chart-insight'>"
        f"<strong>Executive Summary</strong><br>"
        f"• ER rata-rata saat ini <b>{m['avg_er']}%</b>.<br>"
        f"• Tren engagement {'naik' if er_change >= 0 else 'turun'} <b>{abs(er_change):.1f}%</b> dibanding periode sebelumnya.<br>"
        f"• Format terbaik saat ini adalah <b>{best_media}</b>.<br>"
        f"• Konten yang paling kuat adalah <b>{best_content}</b>.<br>"
        f"• Waktu unggah terbaik berada di <b>{best_day} pukul {best_hour:02d}:00</b>.<br>"
        f"• Posting terkuat adalah <b>{top_post.get('KEYWORD', 'N/A')}</b> dengan ER <b>{top_post.get('ER', 0)}%</b>."
        "</div>",
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Followers", f"{m['followers']:,}")
    c2.metric("Total Postingan", f"{m['total_posts']:,}")
    c3.metric("Total Likes", f"{m['total_likes']:,}")
    c4.metric("Total Comments", f"{m['total_comments']:,}")
    c5.metric("Rata-rata ER", f"{m['avg_er']}%")

    c6, c7, c8 = st.columns(3)
    c6.metric("Total Engagement", f"{m['total_engagement']:,}")
    c7.metric("Rata-rata ERR", f"{m['avg_err']}%")
    c8.metric("Rata-rata Likes/Post", f"{m['avg_likes']}")

    st.divider()
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Postingan Terbaik")
        best = m["best_post"]
        st.success(
            f"**{best.get('KEYWORD', 'N/A')}** ({best.get('CONTENT TYPE', '')})\n\n"
            f"Engagement: **{int(best['ENGAGEMENT'])}** | ER: **{best['ER']}%** | "
            f"Likes: {int(best['LIKES'])} | {best['DATETIME']}"
        )
    with col_b:
        st.subheader("Postingan Terendah")
        worst = m["worst_post"]
        st.error(
            f"**{worst.get('KEYWORD', 'N/A')}** ({worst.get('CONTENT TYPE', '')})\n\n"
            f"Engagement: **{int(worst['ENGAGEMENT'])}** | ER: **{worst['ER']}%** | "
            f"Likes: {int(worst['LIKES'])} | {worst['DATETIME']}"
        )

    show_chart(engagement_trend_chart(df), engagement_trend_insight(df))
    show_chart(likes_comments_chart(df), likes_comments_insight(df))


def render_engagement(df: pd.DataFrame):
    st.markdown('<p class="main-header">Engagement Analytics</p>', unsafe_allow_html=True)
    show_chart(engagement_trend_chart(df), engagement_trend_insight(df))
    c1, c2 = st.columns(2)
    with c1:
        show_chart(likes_comments_chart(df), likes_comments_insight(df))
    with c2:
        scatter = px.scatter(
            df, x="LIKES", y="COMMENTS", size="ENGAGEMENT", color="ER",
            hover_data=["KEYWORD", "CONTENT TYPE"],
            title="Korelasi Likes vs Comments",
            color_continuous_scale="Viridis",
        )
        scatter.update_layout(template="plotly_white", height=400)
        show_chart(scatter, scatter_insight(df))

    st.dataframe(
        df[["DATETIME", "KEYWORD", "CONTENT TYPE", "LIKES", "COMMENTS", "ENGAGEMENT", "ER", "ERR"]]
        .sort_values("ENGAGEMENT", ascending=False)
        .head(20),
        use_container_width=True,
        hide_index=True,
    )


def render_content_hashtag(df: pd.DataFrame):
    st.markdown('<p class="main-header">Content & Hashtag Analytics</p>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        show_chart(content_distribution_chart(df), content_distribution_insight(df))
    with c2:
        show_chart(media_type_chart(df), media_type_insight(df))

    show_chart(content_performance_chart(df), content_performance_insight(df))

    st.subheader("Hashtag Analytics")
    c3, c4 = st.columns(2)
    freq = hashtag_frequency(df, 15)
    eng = hashtag_engagement(df, 15)
    with c3:
        show_chart(hashtag_chart(freq, "Hashtag Paling Sering Digunakan"), hashtag_freq_insight(df, freq))
    with c4:
        if not eng.empty:
            fig = px.bar(
                eng, x="avg_er", y="hashtag", orientation="h",
                title="Hashtag dengan ER Tertinggi",
                color="avg_er", color_continuous_scale="Reds",
            )
            fig.update_layout(template="plotly_white", height=450, yaxis=dict(categoryorder="total ascending"))
            show_chart(fig, hashtag_er_insight(df, eng))


def render_posting_time(df: pd.DataFrame):
    st.markdown('<p class="main-header">Analisis Waktu Posting</p>', unsafe_allow_html=True)
    show_chart(posting_time_heatmap(df), posting_heatmap_insight(df))
    c1, c2, c3 = st.columns(3)
    with c1:
        show_chart(posting_by_day_chart(df), posting_day_insight(df))
    with c2:
        show_chart(posting_by_hour_chart(df), posting_hour_insight(df))
    with c3:
        show_chart(time_category_chart(df), time_category_insight(df))


def render_ai_prediction(models: dict, df: pd.DataFrame, fe_df: pd.DataFrame, ml_df: pd.DataFrame):
    st.markdown('<p class="main-header">Prediksi Performa Konten</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sub-header">Isi parameter konten yang mudah dipahami. Sistem akan memprediksi potensi engagement sebelum konten dipublikasikan.</p>',
        unsafe_allow_html=True,
    )

    if not models.get("ready") or fe_df.empty:
        st.warning("Model belum siap. Pastikan dataset ML tersedia.")
        return

    col_form, col_result = st.columns([1, 1])
    day_labels = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
    model_choice = st.selectbox("Metode Prediksi", ["Random Forest", "XGBoost"], key="ai_model_choice")

    with col_form:
        st.subheader("Rencana Posting")
        media = st.selectbox("Jenis Media", sorted(fe_df["MEDIA TYPE"].dropna().unique()))
        content = st.selectbox("Jenis Konten", sorted(fe_df["CONTENT TYPE"].dropna().unique()))
        time_cat = st.selectbox("Kategori Waktu Posting", sorted(fe_df["TIME_CATEGORY"].dropna().unique()))
        month = st.slider("Bulan posting", 1, 12, int(df["MONTH"].median()) if not df.empty else 6)
        day_of_week = st.selectbox("Hari posting", list(range(7)), format_func=lambda x: day_labels[x])
        hour = st.slider("Jam posting", 0, 23, int(df["HOUR"].median()) if not df.empty else 10)
        is_weekend = 1 if day_of_week >= 5 else 0
        hashtag_count = st.slider("Jumlah hashtag", 1, 15, 3)
        keyword_length = st.slider("Panjang keyword/caption", 3, 80, 12)

        if st.button("Prediksi Performa Konten", type="primary"):
            pred = predict_from_simple_inputs(
                models,
                content_type=content,
                media_type=media,
                time_category=time_cat,
                month=month,
                day_of_week=day_of_week,
                hour=hour,
                is_weekend=is_weekend,
                hashtag_count=hashtag_count,
                keyword_length=keyword_length,
                model_name=model_choice,
            )
            st.session_state["last_pred"] = pred
            create_prediction_log(
                st.session_state.get("user", {}).get("id"),
                model_choice,
                pred.get("er"),
                pred.get("err"),
                pred.get("level"),
                json.dumps(
                    {
                        "media_type": media,
                        "content_type": content,
                        "time_category": time_cat,
                        "month": month,
                        "day_of_week": day_of_week,
                        "hour": hour,
                        "hashtag_count": hashtag_count,
                        "keyword_length": keyword_length,
                    }
                ),
            )

    with col_result:
        st.subheader("Hasil Prediksi")
        if "last_pred" in st.session_state and st.session_state["last_pred"].get("er") is not None:
            p = st.session_state["last_pred"]
            st.success(f"**Prediksi Engagement Rate:** {p['er']}%")
            st.info(f"**Prediksi Engagement by Reach:** {p['err']}%")
            level_color = {"High": "🟢", "Medium": "🟡", "Low": "🔴"}.get(p["level"], "")
            st.write(f"**Kategori performa:** {level_color} {p['level']}")
            cls = p.get("classification", {})
            if cls.get("label"):
                st.write(f"**Level ER (AI):** {cls['label']}")
                for label, prob in cls.get("proba", {}).items():
                    st.progress(prob, text=f"{label}: {prob:.1%}")
        else:
            st.caption("Isi form lalu klik prediksi untuk melihat hasil.")

    st.markdown(
        '<div class="chart-insight">Catatan: parameter teknis seperti index, scaling, dan encoding diproses otomatis oleh sistem AI sehingga tim sosial media cukup fokus pada strategi konten.</div>',
        unsafe_allow_html=True,
    )

    if models.get("ready"):
        imp = feature_importance_chart(models, st.session_state.get("ai_model_choice", "Random Forest"))
        if imp is not None:
            label_map = {
                "CONTENT_TYPE_IDX": "Jenis Konten",
                "KEYWORD_IDX": "Kategori Keyword",
                "HASTAGS_IDX": "Pola Hashtag",
                "MONTH": "Bulan Posting",
                "DAY_OF_WEEK": "Hari Posting",
                "HOUR": "Jam Posting",
                "IS_WEEKEND": "Akhir Pekan",
                "FOLLOWERS_SCALED": "Jumlah Followers",
            }
            imp = imp.copy()
            imp["feature"] = imp["feature"].map(lambda x: label_map.get(x, x))
            fig = px.bar(
                imp, x="importance", y="feature", orientation="h",
                title="Faktor yang Paling Mempengaruhi Engagement",
            )
            fig.update_layout(template="plotly_white", height=380)
            show_chart(
                fig,
                "Grafik ini menunjukkan faktor yang paling berpengaruh terhadap potensi engagement. Artinya, jika tim fokus pada elemen yang paling kuat, hasil konten bisa lebih konsisten. Tindakan yang disarankan: prioritaskan konten yang sesuai faktor utama ini dalam perencanaan publikasi.",
            )


def render_recommendations(df: pd.DataFrame):
    st.markdown('<p class="main-header">AI Recommendation System</p>', unsafe_allow_html=True)
    st.markdown(
        f'<p class="sub-header">Rekomendasi strategi konten otomatis berdasarkan {len(df)} posting terfilter</p>',
        unsafe_allow_html=True,
    )
    recs = generate_recommendations(df)
    for r in recs:
        priority_color = {"Tinggi": "#E1306C", "Sedang": "#F77737", "Rendah": "#405DE6"}.get(r["priority"], "#64748b")
        st.markdown(
            f'<div class="rec-card" style="border-left-color:{priority_color}">'
            f'<strong>{r["category"]}</strong> · <em>{r["priority"]}</em><br>'
            f'<b>{r["title"]}</b><br>{r["detail"]}</div>',
            unsafe_allow_html=True,
        )


def render_sentiment(user: dict):
    st.markdown('<p class="main-header">Sentiment Analysis</p>', unsafe_allow_html=True)
    st.info(
        "Analisis sentimen komentar audiens untuk memahami persepsi terhadap konten Instagram."
    )
    mode = st.radio("Input", ["Tempel teks", "Upload CSV"], horizontal=True, key="sentiment_mode")
    texts = []
    source_type = "paste"

    if mode == "Tempel teks":
        raw = clearable_text_area("Satu komentar per baris", "comments_raw", placeholder="Komentar audiens...")
        texts = [t.strip() for t in raw.splitlines() if t.strip()]
    else:
        source_type = "csv"
        up = st.file_uploader("CSV dengan kolom 'comment' atau 'komentar'", type=["csv"], key="sentiment_csv")
        if up:
            cdf = pd.read_csv(up)
            col = "comment" if "comment" in cdf.columns else ("komentar" if "komentar" in cdf.columns else cdf.columns[0])
            texts = cdf[col].dropna().astype(str).tolist()

    if st.button("Analisis Sentimen", type="primary") and texts:
        try:
            result = analyze_comments(texts)
            summary = sentiment_summary(result)
            save_sentiment_results(user.get("id"), source_type, result)
            st.session_state["sentiment_last_summary"] = summary
            st.session_state.pop("sentiment_comments_raw", None)
            st.rerun()
        except ImportError as e:
            st.error(str(e))

    if st.session_state.get("sentiment_last_summary"):
        summary = st.session_state["sentiment_last_summary"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Positif", summary["positif"])
        c2.metric("Netral", summary["netral"])
        c3.metric("Negatif", summary["negatif"])
        c4.metric("Total", summary["total"])
        fig = px.pie(
            names=["Positif", "Netral", "Negatif"],
            values=[summary["positif"], summary["netral"], summary["negatif"]],
            title="Distribusi Sentimen",
            color_discrete_sequence=["#22c55e", "#94a3b8", "#ef4444"],
        )
        st.plotly_chart(fig, use_container_width=True)
        st.markdown(
            '<div class="chart-insight">Distribusi sentimen di atas merepresentasikan hasil analisis terbaru yang telah disimpan ke history.</div>',
            unsafe_allow_html=True,
        )

    st.subheader("History Analisis Sentimen")
    history = list_sentiment_history(500)
    if not history.empty:
        st.dataframe(history, use_container_width=True, hide_index=True)
    else:
        st.caption("Belum ada history analisis.")


def render_data_management(df: pd.DataFrame):
    st.markdown('<p class="main-header">Data Management</p>', unsafe_allow_html=True)
    tab1, tab2, tab3, tab4 = st.tabs(["Upload Dataset", "CRUD Posting", "Export", "History"])

    with tab1:
        st.subheader("Upload Data Bulanan (CSV/XLSX)")
        uploaded = st.file_uploader("Upload file insight Instagram", type=["csv", "xlsx"])
        if uploaded is not None:
            raw = pd.read_csv(uploaded) if uploaded.name.endswith(".csv") else pd.read_excel(uploaded)
            st.dataframe(raw.head(10), hide_index=True, use_container_width=True)
            if st.button("Simpan Data ke Database", type="primary"):
                prepared = prepare_insight_df(raw)
                user_id = st.session_state.get("user", {}).get("id")
                n = sync_csv_to_sqlite(prepared, uploaded_by=user_id)
                st.success(f"{n} baris tersimpan.")

    with tab2:
        st.subheader("CRUD Data Posting")
        post_df = list_posts(300)
        st.dataframe(post_df, hide_index=True, use_container_width=True)
        c0, c1, c2 = st.columns(3)
        with c0:
            st.caption("Create posting manual")
            dt = st.date_input("Tanggal posting")
            tm = st.time_input("Jam posting")
            media = st.selectbox("Media type", ["Image", "Video", "Carousel", "Reels"])
            content_type = st.text_input("Content type", "Information")
            keyword = st.text_input("Keyword", "Konten Baru")
            followers = int(st.number_input("Followers", min_value=0, value=0))
            likes_new = int(st.number_input("Likes posting baru", min_value=0, value=0))
            comments_new = int(st.number_input("Comments posting baru", min_value=0, value=0))
            er_new = float(st.number_input("ER posting baru", min_value=0.0, value=0.0))
            err_new = float(st.number_input("ERR posting baru", min_value=0.0, value=0.0))
            if st.button("Create Posting"):
                dt_full = pd.Timestamp.combine(dt, tm)
                row = {
                    "datetime": dt_full.isoformat(),
                    "media_type": media,
                    "content_type": content_type,
                    "keyword": keyword,
                    "followers": followers,
                    "views": 0,
                    "likes": likes_new,
                    "comments": comments_new,
                    "reposts": 0,
                    "shares": 0,
                    "saved": 0,
                    "engagement": likes_new + comments_new,
                    "account_reached": 0,
                    "hashtags": "",
                    "er": er_new,
                    "err": err_new,
                    "year": dt_full.year,
                    "month": dt_full.month,
                    "day": dt_full.day,
                    "hour": dt_full.hour,
                    "day_of_week": dt_full.weekday(),
                    "is_weekend": 1 if dt_full.weekday() >= 5 else 0,
                    "time_category": "Manual",
                }
                row_id = add_post(row, uploaded_by=st.session_state.get("user", {}).get("id"))
                st.success(f"Posting baru berhasil dibuat (ID: {row_id}).")
        with c1:
            edit_id = int(st.number_input("ID posting untuk update", min_value=1, value=1, step=1))
            likes = int(st.number_input("Likes baru", min_value=0, value=0))
            comments = int(st.number_input("Comments baru", min_value=0, value=0))
            er = float(st.number_input("ER baru", min_value=0.0, value=0.0))
            err = float(st.number_input("ERR baru", min_value=0.0, value=0.0))
            if st.button("Update Posting"):
                update_post(edit_id, likes, comments, er, err)
                st.success("Posting berhasil diupdate.")
        with c2:
            del_id = int(st.number_input("ID posting untuk delete", min_value=1, value=1, step=1))
            if st.button("Delete Posting"):
                delete_post(del_id)
                st.warning("Posting dihapus.")

    with tab3:
        st.subheader("Export Laporan")
        summary = overview_metrics(df) if not df.empty else {}
        excel = to_excel_bytes(df, summary)
        user_id = st.session_state.get("user", {}).get("id")
        if st.download_button(
            "Download Excel",
            excel,
            "instagram_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ):
            create_report_log("Instagram Analytics Report", "all-time", user_id, "xlsx")
        if st.download_button("Download CSV", to_csv_bytes(df), "instagram_report.csv", mime="text/csv"):
            create_report_log("Instagram Analytics Report", "all-time", user_id, "csv")

    with tab4:
        st.subheader("Histori Reports")
        st.dataframe(list_reports(200), hide_index=True, use_container_width=True)
        st.subheader("Histori Predictions")
        st.dataframe(list_predictions(200), hide_index=True, use_container_width=True)


def _ensure_seed_data():
    df = get_main_dataset(use_db=True)
    if df.empty and IG_CLEANED.exists():
        prepared = prepare_insight_df(load_csv(IG_CLEANED))
        sync_csv_to_sqlite(prepared, uploaded_by=1)
        get_main_dataset.clear()


def main():
    _init_database()
    init_app_state()
    _ensure_seed_data()
    models = _load_ml()

    user = restore_login()
    if user is None:
        render_auth()
        return

    st.sidebar.image(
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e7/Instagram_logo_2016.svg/132px-Instagram_logo_2016.svg.png",
        width=80,
    )
    st.sidebar.markdown("## 📊 IG Analytics")
    st.sidebar.caption("AI-Powered Dashboard")

    st.sidebar.success(f"Login sebagai {user['username']} ({user['role']})")
    if st.sidebar.button("Logout"):
        clear_login()
        st.rerun()


    df = get_main_dataset(use_db=True)
    if df.empty:
        st.warning("Database belum memiliki data. Upload data di menu Data Management.")
        df = get_main_dataset(use_db=False)
        if df.empty:
            st.stop()

    fe_df = get_fe_dataset()
    ml_df = get_ml_dataset()
    df = sidebar_filters(df)

    pages = {
        "Overview": render_overview,
        "Engagement": render_engagement,
        "Content & Hashtag": render_content_hashtag,
        "Waktu Posting": render_posting_time,
        "Rekomendasi": render_recommendations,
        "Profile": lambda d: render_profile(user),
    }
    if user["role"] == "admin":
        pages["AI Prediction"] = lambda d: render_ai_prediction(models, d, fe_df, ml_df)
        pages["Sentiment"] = lambda d: render_sentiment(user)
        pages["Data Management"] = render_data_management

    page_keys = list(pages.keys())
    saved = get_persisted_page(page_keys[0])
    default_idx = page_keys.index(saved) if saved in page_keys else 0
    choice = st.sidebar.radio("Navigation", page_keys, index=default_idx, key="nav_page")
    persist_page(choice)
    st.sidebar.divider()
    st.sidebar.markdown(f"**{len(df)}** posting | ER avg **{df['ER'].mean():.2f}%**")

    pages[choice](df)

    st.sidebar.markdown(
        '<div class="sidebar-watermark">Created by Lisa & Adel @2026</div>',
        unsafe_allow_html=True,
    )

if __name__ == "__main__":
    main()
