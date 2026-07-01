"""Optional Instagram data refresh via instaloader (no official Meta API)."""

from datetime import datetime

import pandas as pd

def scrape_profile_posts(username: str, max_posts: int = 50) -> tuple[pd.DataFrame | None, str]:
    try:
        import instaloader
    except ImportError:
        return None, "Instaloader belum terpasang. Jalankan: pip install instaloader"

    try:
        loader = instaloader.Instaloader(
            download_pictures=False,
            download_videos=False,
            download_video_thumbnails=False,
            save_metadata=False,
            compress_json=False,
        )
        profile = instaloader.Profile.from_username(loader.context, username)
        rows = []
        for i, post in enumerate(profile.get_posts()):
            if i >= max_posts:
                break
            dt = post.date_utc
            media = "Video" if post.is_video else "Image"
            rows.append({
                "DATETIME": dt.isoformat(),
                "MEDIA TYPE": media,
                "CONTENT TYPE": "Scraped",
                "KEYWORD": (post.caption or "")[:80],
                "FOLLOWERS": profile.followers,
                "VIEWS": post.video_view_count or 0,
                "LIKES": post.likes,
                "COMMENTS": post.comments,
                "REPOSTS": 0,
                "SHARES": 0,
                "SAVED": 0,
                "ENGAGEMENT": post.likes + post.comments,
                "ACCOUNT REACHED": 0,
                "HASTAGS": " ".join(post.caption_hashtags) if post.caption_hashtags else "",
                "ER": round((post.likes + post.comments) / max(profile.followers, 1) * 100, 2),
                "ERR": 0,
                "YEAR": dt.year,
                "MONTH": dt.month,
                "DAY": dt.day,
                "HOUR": dt.hour,
                "MINUTE": dt.minute,
                "SECOND": dt.second,
                "DAY_OF_WEEK": dt.weekday(),
                "WEEK_OF_YEAR": dt.isocalendar()[1],
                "IS_WEEKEND": 1 if dt.weekday() >= 5 else 0,
                "TIME_CATEGORY": _time_category(dt.hour),
            })
        if not rows:
            return None, "Tidak ada posting ditemukan."
        return pd.DataFrame(rows), f"Berhasil mengambil {len(rows)} posting dari @{username}."
    except Exception as exc:
        return None, f"Scraping gagal: {exc}"


def _time_category(hour: int) -> str:
    if 5 <= hour < 11:
        return "Pagi Hari"
    if 11 <= hour < 15:
        return "Siang Hari"
    if 15 <= hour < 18:
        return "Sore Hari"
    if 18 <= hour < 24:
        return "Malam Hari"
    return "Dini Hari"
