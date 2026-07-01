import pandas as pd

from src.analytics import hashtag_engagement
from src.config import DAY_NAMES


def generate_recommendations(df: pd.DataFrame) -> list[dict]:
    if df.empty:
        return []

    recs = []

    best_hour = df.groupby("HOUR")["ER"].mean().idxmax()
    best_day = df.groupby("DAY_OF_WEEK")["ER"].mean().idxmax()
    day_name = DAY_NAMES[int(best_day)] if int(best_day) < len(DAY_NAMES) else str(best_day)
    recs.append({
        "category": "Waktu Upload",
        "title": "Jam & hari unggahan optimal",
        "detail": f"Unggah konten pada hari {day_name} sekitar pukul {int(best_hour):02d}:00 "
                  f"untuk memaksimalkan engagement rate historis.",
        "priority": "Tinggi",
    })

    best_time_cat = df.groupby("TIME_CATEGORY")["ER"].mean().idxmax()
    recs.append({
        "category": "Kategori Waktu",
        "title": "Slot waktu terbaik",
        "detail": f"Kategori waktu '{best_time_cat}' menunjukkan ER tertinggi dalam dataset Anda.",
        "priority": "Sedang",
    })

    content_perf = df.groupby("CONTENT TYPE")["ER"].mean().sort_values(ascending=False)
    top_content = content_perf.index[0]
    recs.append({
        "category": "Jenis Konten",
        "title": "Format konten paling efektif",
        "detail": f"Konten '{top_content}' memiliki ER rata-rata {content_perf.iloc[0]:.2f}% — "
                  f"pertimbangkan untuk meningkatkan proporsi jenis ini.",
        "priority": "Tinggi",
    })

    media_perf = df.groupby("MEDIA TYPE")["ER"].mean()
    best_media = media_perf.idxmax()
    recs.append({
        "category": "Media Type",
        "title": "Image vs Video",
        "detail": f"{best_media} unggulan dengan ER {media_perf.max():.2f}% vs "
                  f"{media_perf.min():.2f}% pada tipe lainnya.",
        "priority": "Sedang",
    })

    tag_df = hashtag_engagement(df, top_n=5)
    if not tag_df.empty:
        top_tag = tag_df.iloc[0]["hashtag"]
        recs.append({
            "category": "Hashtag",
            "title": "Hashtag berperforma tinggi",
            "detail": f"Gunakan hashtag {top_tag} (ER rata-rata {tag_df.iloc[0]['avg_er']:.2f}%) "
                      f"bersama 3–5 tag relevan lainnya.",
            "priority": "Tinggi",
        })

    optimal_tags = int(df["HASTAGS"].dropna().astype(str).apply(
        lambda x: len([t for t in x.split(",") if "#" in t])
    ).median())
    recs.append({
        "category": "Strategi Hashtag",
        "title": "Jumlah hashtag optimal",
        "detail": f"Posting terbaik historis menggunakan sekitar {optimal_tags} hashtag per unggahan.",
        "priority": "Sedang",
    })

    weekend_er = df.groupby("IS_WEEKEND")["ER"].mean()
    if len(weekend_er) >= 2:
        prefer_weekend = weekend_er.get(1, 0) > weekend_er.get(0, 0)
        recs.append({
            "category": "Weekend vs Weekday",
            "title": "Pola akhir pekan",
            "detail": "Akhir pekan lebih efektif untuk engagement." if prefer_weekend
                      else "Hari kerja lebih efektif — fokuskan jadwal utama di Senin–Jumat.",
            "priority": "Rendah",
        })

    high_posts = df.nlargest(5, "ER")
    common_kw = high_posts["CONTENT TYPE"].mode()
    if len(common_kw):
        recs.append({
            "category": "Pola Konten Sukses",
            "title": "Replikasi posting top 5",
            "detail": f"5 posting ER tertinggi didominasi kategori '{common_kw.iloc[0]}'. "
                      f"Replikasi struktur caption & visual serupa.",
            "priority": "Tinggi",
        })

    return recs
