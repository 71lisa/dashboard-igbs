import pandas as pd

from src.config import DAY_NAMES


def engagement_trend_insight(df: pd.DataFrame) -> str:
    daily = df.groupby("post_date", as_index=False).agg(engagement=("ENGAGEMENT", "sum"), er=("ER", "mean"))
    if daily.empty:
        return "Belum ada data untuk menjelaskan tren engagement."
    peak = daily.loc[daily["engagement"].idxmax()]
    avg_er = daily["er"].mean()
    trend = "meningkat" if daily["engagement"].iloc[-1] >= daily["engagement"].iloc[0] else "menurun"
    action = "pertahankan pola konten yang sedang bekerja" if trend == "meningkat" else "evaluasi jenis konten dan jadwal unggah"
    return (
        f"Grafik ini menunjukkan arah performa akun dari waktu ke waktu. "
        f"Artinya, engagement secara keseluruhan {trend} dan puncak tertinggi terjadi pada {peak['post_date']}. "
        f"Tindakan yang disarankan: {action}."
    )


def likes_comments_insight(df: pd.DataFrame) -> str:
    total_likes = int(df["LIKES"].sum())
    total_comments = int(df["COMMENTS"].sum())
    ratio = total_likes / max(total_comments, 1)
    meaning = "audiens cenderung memberi reaksi cepat daripada berdiskusi" if ratio > 3 else "audiens cukup aktif terlibat dalam percakapan"
    action = "tambahkan ajakan interaksi seperti pertanyaan atau CTA" if ratio > 3 else "pertahankan konten yang memancing diskusi"
    return (
        f"Grafik ini membandingkan respons like dan komentar. "
        f"Artinya, {meaning}. Tindakan yang disarankan: {action}."
    )


def content_distribution_insight(df: pd.DataFrame) -> str:
    top = df["CONTENT TYPE"].value_counts().idxmax()
    share = df["CONTENT TYPE"].value_counts().iloc[0] / len(df) * 100
    return (
        f"Grafik ini menunjukkan komposisi konten yang paling sering dipakai. "
        f"Artinya, {top} menjadi pilar utama saat ini dengan porsi sekitar {share:.1f}%. "
        f"Tindakan yang disarankan: pertahankan fokus pada format ini sambil menyeimbangkan jenis konten lain agar audiens tidak bosan."
    )


def media_type_insight(df: pd.DataFrame) -> str:
    perf = df.groupby("MEDIA TYPE")["ER"].mean()
    best = perf.idxmax()
    return (
        f"Grafik ini menunjukkan format yang paling efektif untuk engagement. "
        f"Artinya, {best} memberi hasil terbaik saat ini dengan ER sekitar {perf.max():.2f}%. "
        f"Tindakan yang disarankan: prioritaskan format ini dalam kalender konten berikutnya."
    )


def content_performance_insight(df: pd.DataFrame) -> str:
    perf = df.groupby("CONTENT TYPE")["ER"].mean().sort_values(ascending=False)
    best, worst = perf.index[0], perf.index[-1]
    return (
        f"Grafik ini mengukur performa tiap jenis konten. "
        f"Artinya, {best} paling kuat saat ini, sementara {worst} masih perlu perbaikan. "
        f"Tindakan yang disarankan: perbanyak konten serupa dengan {best} dan evaluasi ulang pendekatan untuk {worst}."
    )


def hashtag_freq_insight(df: pd.DataFrame, freq_df: pd.DataFrame) -> str:
    if freq_df.empty:
        return "Belum ada hashtag yang dapat dianalisis."
    top = freq_df.iloc[0]
    return (
        f"Grafik ini menunjukkan hashtag yang paling sering dipakai. "
        f"Artinya, {top['hashtag']} sudah menjadi bagian dari bahasa konten akun. "
        f"Tindakan yang disarankan: gunakan tag ini secara konsisten dan kombinasikan dengan tag pendukung yang relevan."
    )


def hashtag_er_insight(df: pd.DataFrame, eng_df: pd.DataFrame) -> str:
    if eng_df.empty:
        return "Belum ada hashtag dengan performa ER yang cukup untuk dianalisis."
    top = eng_df.iloc[0]
    return (
        f"Grafik ini menilai hashtag berdasarkan efeknya pada engagement. "
        f"Artinya, {top['hashtag']} paling kuat saat ini dengan ER rata-rata {top['avg_er']:.2f}%. "
        f"Tindakan yang disarankan: masukkan tag ini ke dalam konten yang ingin diperkuat performanya."
    )


def posting_heatmap_insight(df: pd.DataFrame) -> str:
    heat = df.groupby(["DAY_OF_WEEK", "HOUR"])["ER"].mean()
    if heat.empty:
        return "Data waktu posting belum cukup."
    best = heat.idxmax()
    day_name = DAY_NAMES[int(best[0])] if int(best[0]) < len(DAY_NAMES) else str(best[0])
    return (
        f"Grafik ini menunjukkan slot waktu yang paling efektif. "
        f"Artinya, {day_name} pukul {int(best[1]):02d}:00 menjadi momen terbaik untuk unggah. "
        f"Tindakan yang disarankan: jadwalkan konten prioritas di jam tersebut."
    )


def posting_day_insight(df: pd.DataFrame) -> str:
    daily = df.groupby("DAY_OF_WEEK")["ER"].mean()
    best = daily.idxmax()
    day_name = DAY_NAMES[int(best)] if int(best) < len(DAY_NAMES) else str(best)
    return (
        f"Grafik ini mengidentifikasi hari yang paling baik untuk posting. "
        f"Artinya, {day_name} memberi hasil terbaik. Tindakan yang disarankan: fokuskan publikasi utama di hari tersebut."
    )


def posting_hour_insight(df: pd.DataFrame) -> str:
    hourly = df.groupby("HOUR")["ER"].mean()
    best = int(hourly.idxmax())
    return (
        f"Grafik ini menunjukkan jam unggah yang paling efektif. "
        f"Artinya, pukul {best:02d}:00 memberi performa terbaik. Tindakan yang disarankan: gunakan slot ini untuk konten yang ingin dipacu engagement-nya."
    )


def time_category_insight(df: pd.DataFrame) -> str:
    tc = df.groupby("TIME_CATEGORY")["ER"].mean().sort_values(ascending=False)
    return (
        f"Grafik ini menunjukkan efektivitas kategori waktu publikasi. "
        f"Artinya, {tc.index[0]} paling kuat saat ini, sedangkan {tc.index[-1]} perlu evaluasi. "
        f"Tindakan yang disarankan: prioritaskan slot yang paling efektif dan kurangi beban posting di slot yang lemah."
    )


def scatter_insight(df: pd.DataFrame) -> str:
    corr = df[["LIKES", "COMMENTS"]].corr().iloc[0, 1]
    return (
        f"Grafik ini melihat hubungan antara respon like dan komentar. "
        f"Artinya, korelasinya sebesar {corr:.2f}, sehingga konten yang menarik lebih banyak like cenderung juga mendorong komentar. "
        f"Tindakan yang disarankan: sisipkan CTA yang mendorong audiens memberi komentar di konten berpotensi tinggi."
    )
