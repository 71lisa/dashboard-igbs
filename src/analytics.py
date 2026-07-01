import re
from collections import Counter

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.config import DAY_NAMES


def overview_metrics(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}
    latest_followers = int(df.sort_values("DATETIME")["FOLLOWERS"].iloc[-1])
    return {
        "total_posts": len(df),
        "total_likes": int(df["LIKES"].sum()),
        "total_comments": int(df["COMMENTS"].sum()),
        "total_engagement": int(df["ENGAGEMENT"].sum()),
        "avg_er": round(df["ER"].mean(), 2),
        "avg_err": round(df["ERR"].mean(), 2),
        "followers": latest_followers,
        "avg_likes": round(df["LIKES"].mean(), 1),
        "best_post": df.loc[df["ENGAGEMENT"].idxmax()],
        "worst_post": df.loc[df["ENGAGEMENT"].idxmin()],
    }


def _filter_date_bounds(start, end, tz) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Align naive date inputs with tz-aware DATETIME columns."""
    start = pd.Timestamp(start).normalize()
    end = pd.Timestamp(end).normalize() + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    if tz is not None:
        start = start.tz_localize(tz) if start.tzinfo is None else start.tz_convert(tz)
        end = end.tz_localize(tz) if end.tzinfo is None else end.tz_convert(tz)
    return start, end


def filter_dataframe(
    df: pd.DataFrame,
    date_range: tuple | None = None,
    media_types: list | None = None,
    content_types: list | None = None,
) -> pd.DataFrame:
    out = df.copy()
    if date_range and len(date_range) == 2:
        tz = out["DATETIME"].dt.tz
        start, end = _filter_date_bounds(date_range[0], date_range[1], tz)
        out = out[(out["DATETIME"] >= start) & (out["DATETIME"] <= end)]
    if media_types:
        out = out[out["MEDIA TYPE"].isin(media_types)]
    if content_types:
        out = out[out["CONTENT TYPE"].isin(content_types)]
    return out


def engagement_trend_chart(df: pd.DataFrame) -> go.Figure:
    daily = (
        df.groupby("post_date", as_index=False)
        .agg(engagement=("ENGAGEMENT", "sum"), er=("ER", "mean"), posts=("ENGAGEMENT", "count"))
    )
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=daily["post_date"],
            y=daily["engagement"],
            name="Total Engagement",
            mode="lines+markers",
            line=dict(color="#E1306C", width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=daily["post_date"],
            y=daily["er"],
            name="Rata-rata ER (%)",
            mode="lines",
            yaxis="y2",
            line=dict(color="#405DE6", dash="dot"),
        )
    )
    fig.update_layout(
        title="Tren Engagement & Engagement Rate",
        xaxis_title="Tanggal",
        yaxis=dict(title="Engagement"),
        yaxis2=dict(title="ER (%)", overlaying="y", side="right"),
        template="plotly_white",
        height=420,
        legend=dict(orientation="h", y=1.12),
        hovermode="x unified",
    )
    return fig


def likes_comments_chart(df: pd.DataFrame) -> go.Figure:
    monthly = (
        df.groupby("post_month", as_index=False)
        .agg(likes=("LIKES", "sum"), comments=("COMMENTS", "sum"))
        .sort_values("post_month")
    )
    fig = go.Figure()
    fig.add_trace(go.Bar(x=monthly["post_month"], y=monthly["likes"], name="Likes", marker_color="#F77737"))
    fig.add_trace(go.Bar(x=monthly["post_month"], y=monthly["comments"], name="Comments", marker_color="#833AB4"))
    fig.update_layout(
        barmode="group",
        title="Perkembangan Likes & Comments (Bulanan)",
        xaxis_title="Bulan",
        yaxis_title="Jumlah",
        template="plotly_white",
        height=400,
    )
    return fig


def content_distribution_chart(df: pd.DataFrame) -> go.Figure:
    counts = df["CONTENT TYPE"].value_counts().reset_index()
    counts.columns = ["content_type", "count"]
    fig = px.pie(
        counts,
        values="count",
        names="content_type",
        title="Distribusi Jenis Konten",
        color_discrete_sequence=px.colors.sequential.RdPu,
        hole=0.4,
    )
    fig.update_layout(template="plotly_white", height=400)
    return fig


def content_performance_chart(df: pd.DataFrame) -> go.Figure:
    perf = (
        df.groupby("CONTENT TYPE", as_index=False)
        .agg(avg_er=("ER", "mean"), avg_engagement=("ENGAGEMENT", "mean"), posts=("ENGAGEMENT", "count"))
        .sort_values("avg_er", ascending=True)
    )
    fig = px.bar(
        perf,
        x="avg_er",
        y="CONTENT TYPE",
        orientation="h",
        color="avg_engagement",
        color_continuous_scale="Viridis",
        title="Performa Rata-rata per Jenis Konten",
        labels={"avg_er": "Rata-rata ER (%)", "CONTENT TYPE": "Jenis Konten"},
    )
    fig.update_layout(template="plotly_white", height=450)
    return fig


def media_type_chart(df: pd.DataFrame) -> go.Figure:
    perf = df.groupby("MEDIA TYPE", as_index=False).agg(
        avg_er=("ER", "mean"), total_engagement=("ENGAGEMENT", "sum")
    )
    fig = px.bar(
        perf,
        x="MEDIA TYPE",
        y="avg_er",
        color="MEDIA TYPE",
        text="avg_er",
        title="Perbandingan Media Type (Image vs Video)",
    )
    fig.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
    fig.update_layout(template="plotly_white", showlegend=False, height=380)
    return fig


def _extract_hashtags(series: pd.Series) -> list[str]:
    tags = []
    for val in series.dropna().astype(str):
        tags.extend(re.findall(r"#\w+", val.lower()))
    return tags


def hashtag_frequency(df: pd.DataFrame, top_n: int = 15) -> pd.DataFrame:
    counter = Counter(_extract_hashtags(df["HASTAGS"]))
    rows = [{"hashtag": k, "count": v} for k, v in counter.most_common(top_n)]
    return pd.DataFrame(rows)


def hashtag_engagement(df: pd.DataFrame, top_n: int = 15) -> pd.DataFrame:
    rows = []
    for val, er, eng in zip(df["HASTAGS"], df["ER"], df["ENGAGEMENT"]):
        if pd.isna(val):
            continue
        for tag in re.findall(r"#\w+", str(val).lower()):
            rows.append({"hashtag": tag, "er": er, "engagement": eng})
    if not rows:
        return pd.DataFrame(columns=["hashtag", "avg_er", "total_engagement", "usage"])
    tag_df = pd.DataFrame(rows)
    agg = (
        tag_df.groupby("hashtag", as_index=False)
        .agg(avg_er=("er", "mean"), total_engagement=("engagement", "sum"), usage=("hashtag", "count"))
        .sort_values("avg_er", ascending=False)
        .head(top_n)
    )
    return agg


def hashtag_chart(freq_df: pd.DataFrame, title: str) -> go.Figure:
    fig = px.bar(
        freq_df,
        x="count" if "count" in freq_df.columns else "avg_er",
        y="hashtag",
        orientation="h",
        title=title,
        color_discrete_sequence=["#E1306C"],
    )
    fig.update_layout(template="plotly_white", height=450, yaxis=dict(categoryorder="total ascending"))
    return fig


def posting_time_heatmap(df: pd.DataFrame) -> go.Figure:
    heat = (
        df.groupby(["DAY_OF_WEEK", "HOUR"], as_index=False)
        .agg(avg_er=("ER", "mean"))
    )
    pivot = heat.pivot(index="DAY_OF_WEEK", columns="HOUR", values="avg_er").fillna(0)
    pivot.index = [DAY_NAMES[int(i)] if int(i) < len(DAY_NAMES) else str(i) for i in pivot.index]
    fig = px.imshow(
        pivot,
        labels=dict(x="Jam", y="Hari", color="ER (%)"),
        title="Heatmap Waktu Posting vs Engagement Rate",
        color_continuous_scale="RdYlGn",
        aspect="auto",
    )
    fig.update_layout(template="plotly_white", height=420)
    return fig


def posting_by_day_chart(df: pd.DataFrame) -> go.Figure:
    daily = df.groupby("DAY_OF_WEEK", as_index=False).agg(avg_er=("ER", "mean"), posts=("ER", "count"))
    daily["day_name"] = daily["DAY_OF_WEEK"].apply(
        lambda x: DAY_NAMES[int(x)] if int(x) < len(DAY_NAMES) else str(x)
    )
    fig = px.bar(daily, x="day_name", y="avg_er", color="avg_er", title="ER Rata-rata per Hari")
    fig.update_layout(template="plotly_white", showlegend=False, height=360)
    return fig


def posting_by_hour_chart(df: pd.DataFrame) -> go.Figure:
    hourly = df.groupby("HOUR", as_index=False).agg(avg_er=("ER", "mean"))
    fig = px.line(
        hourly,
        x="HOUR",
        y="avg_er",
        markers=True,
        title="ER Rata-rata per Jam Unggahan",
    )
    fig.update_layout(template="plotly_white", height=360, xaxis=dict(dtick=1))
    return fig


def time_category_chart(df: pd.DataFrame) -> go.Figure:
    tc = df.groupby("TIME_CATEGORY", as_index=False).agg(avg_er=("ER", "mean"), count=("ER", "count"))
    fig = px.bar(tc, x="TIME_CATEGORY", y="avg_er", color="TIME_CATEGORY", title="Performa Kategori Waktu")
    fig.update_layout(template="plotly_white", showlegend=False, height=360)
    return fig
