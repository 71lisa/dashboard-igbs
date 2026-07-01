import secrets
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import bcrypt
import pandas as pd

from src.config import DATA_DIR, DB_PATH

PROFILE_DIR = DATA_DIR / "profiles"


COLUMN_MAP = {
    "datetime": "DATETIME",
    "media_type": "MEDIA TYPE",
    "content_type": "CONTENT TYPE",
    "keyword": "KEYWORD",
    "followers": "FOLLOWERS",
    "views": "VIEWS",
    "likes": "LIKES",
    "comments": "COMMENTS",
    "reposts": "REPOSTS",
    "shares": "SHARES",
    "saved": "SAVED",
    "engagement": "ENGAGEMENT",
    "account_reached": "ACCOUNT REACHED",
    "hashtags": "HASTAGS",
    "er": "ER",
    "err": "ERR",
    "year": "YEAR",
    "month": "MONTH",
    "day": "DAY",
    "hour": "HOUR",
    "day_of_week": "DAY_OF_WEEK",
    "is_weekend": "IS_WEEKEND",
    "time_category": "TIME_CATEGORY",
}


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE,
            full_name TEXT,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS instagram_posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            datetime TEXT,
            media_type TEXT,
            content_type TEXT,
            keyword TEXT,
            followers INTEGER,
            views INTEGER,
            likes INTEGER,
            comments INTEGER,
            reposts INTEGER,
            shares INTEGER,
            saved INTEGER,
            engagement INTEGER,
            account_reached REAL,
            hashtags TEXT,
            er REAL,
            err REAL,
            year INTEGER,
            month INTEGER,
            day INTEGER,
            hour INTEGER,
            day_of_week INTEGER,
            is_weekend INTEGER,
            time_category TEXT,
            source TEXT DEFAULT 'upload',
            uploaded_by INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (uploaded_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_name TEXT NOT NULL,
            period TEXT,
            generated_by INTEGER,
            file_type TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (generated_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            model_name TEXT,
            predicted_er REAL,
            predicted_err REAL,
            predicted_level TEXT,
            payload_json TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS user_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            session_token TEXT UNIQUE NOT NULL,
            expires_at TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS password_resets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            token TEXT UNIQUE NOT NULL,
            expires_at TEXT NOT NULL,
            used INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS sentiment_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            source_type TEXT,
            comment TEXT,
            polarity REAL,
            sentiment TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE INDEX IF NOT EXISTS idx_ig_posts_datetime ON instagram_posts(datetime);
        """
    )
    _migrate_users_table(conn)
    _migrate_sentiment_history_table(conn)
    seed_default_admin(conn)
    conn.commit()


def _migrate_users_table(conn: sqlite3.Connection) -> None:
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "email" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN email TEXT")
    if "profile_picture" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN profile_picture TEXT")


def _migrate_sentiment_history_table(conn: sqlite3.Connection) -> None:
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(sentiment_history)").fetchall()}
    if "source_type" not in cols:
        conn.execute("ALTER TABLE sentiment_history ADD COLUMN source_type TEXT")


def seed_default_admin(conn: sqlite3.Connection) -> None:
    row = conn.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()
    if row is None:
        conn.execute(
            """
            INSERT INTO users (username, email, full_name, password_hash, role)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("admin", "admin@dashboard.com", "Administrator", _hash_password("Admin*123"), "admin"),
        )


def create_user(username: str, email: str, full_name: str, password: str, role: str = "user") -> tuple[bool, str]:
    conn = get_connection()
    init_db(conn)
    try:
        conn.execute(
            """
            INSERT INTO users (username, email, full_name, password_hash, role)
            VALUES (?, ?, ?, ?, ?)
            """,
            (username.strip(), email.strip().lower(), full_name.strip(), _hash_password(password), role),
        )
        conn.commit()
        return True, "User berhasil dibuat."
    except sqlite3.IntegrityError:
        return False, "Username atau email sudah digunakan."
    finally:
        conn.close()


def get_user_by_id(user_id: int) -> dict | None:
    conn = get_connection()
    init_db(conn)
    row = conn.execute(
        "SELECT id, username, email, full_name, role, profile_picture, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def user_exists_by_email(email: str) -> bool:
    conn = get_connection()
    init_db(conn)
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
    conn.close()
    return row is not None


def authenticate_user(identity: str, password: str) -> dict | None:
    conn = get_connection()
    init_db(conn)
    row = conn.execute(
        """
        SELECT id, username, email, full_name, role, password_hash, profile_picture
        FROM users
        WHERE email = ?
        """,
        (identity.strip().lower(),),
    ).fetchone()
    conn.close()
    if row is None or not _verify_password(password, row["password_hash"]):
        return None
    out = dict(row)
    out.pop("password_hash", None)
    return out


def create_session(user_id: int, token: str, expires_at: str) -> None:
    conn = get_connection()
    init_db(conn)
    conn.execute(
        "INSERT INTO user_sessions (user_id, session_token, expires_at) VALUES (?, ?, ?)",
        (user_id, token, expires_at),
    )
    conn.commit()
    conn.close()


def get_user_by_session(token: str) -> dict | None:
    conn = get_connection()
    init_db(conn)
    row = conn.execute(
        """
        SELECT u.id, u.username, u.email, u.full_name, u.role, u.profile_picture
        FROM user_sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.session_token = ? AND s.expires_at > ?
        """,
        (token, datetime.utcnow().isoformat()),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_session(token: str) -> None:
    conn = get_connection()
    init_db(conn)
    conn.execute("DELETE FROM user_sessions WHERE session_token = ?", (token,))
    conn.commit()
    conn.close()


def create_password_reset(email: str) -> tuple[bool, str, str | None]:
    conn = get_connection()
    init_db(conn)
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
    if row is None:
        conn.close()
        return False, "Email tidak terdaftar.", None
    token = secrets.token_urlsafe(24)
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    conn.execute(
        "INSERT INTO password_resets (user_id, token, expires_at) VALUES (?, ?, ?)",
        (row["id"], token, expires),
    )
    conn.commit()
    conn.close()
    return True, "Token reset dibuat.", token


def reset_password_with_token(token: str, new_password: str) -> tuple[bool, str]:
    conn = get_connection()
    init_db(conn)
    row = conn.execute(
        """
        SELECT user_id FROM password_resets
        WHERE token = ? AND used = 0 AND expires_at > ?
        """,
        (token, datetime.utcnow().isoformat()),
    ).fetchone()
    if row is None:
        conn.close()
        return False, "Token tidak valid atau sudah kadaluarsa."
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (_hash_password(new_password), row["user_id"]),
    )
    conn.execute("UPDATE password_resets SET used = 1 WHERE token = ?", (token,))
    conn.commit()
    conn.close()
    return True, "Password berhasil direset."


def update_profile_picture(user_id: int, file_bytes: bytes, ext: str = "jpg") -> str:
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    path = PROFILE_DIR / f"user_{user_id}.{ext}"
    path.write_bytes(file_bytes)
    conn = get_connection()
    init_db(conn)
    conn.execute("UPDATE users SET profile_picture = ? WHERE id = ?", (str(path), user_id))
    conn.commit()
    conn.close()
    return str(path)


def update_user_profile(
    user_id: int,
    password: str,
    *,
    username: str | None = None,
    email: str | None = None,
    full_name: str | None = None,
    new_password: str | None = None,
) -> tuple[bool, str]:
    conn = get_connection()
    init_db(conn)
    row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None or not _verify_password(password, row["password_hash"]):
        conn.close()
        return False, "Password verifikasi salah."
    try:
        if username is not None:
            conn.execute("UPDATE users SET username = ? WHERE id = ?", (username.strip(), user_id))
        if email is not None:
            conn.execute("UPDATE users SET email = ? WHERE id = ?", (email.strip().lower(), user_id))
        if full_name is not None:
            conn.execute("UPDATE users SET full_name = ? WHERE id = ?", (full_name.strip(), user_id))
        if new_password is not None:
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (_hash_password(new_password), user_id),
            )
        conn.commit()
        return True, "Profil berhasil diperbarui."
    except sqlite3.IntegrityError:
        return False, "Username atau email sudah digunakan."
    finally:
        conn.close()


def delete_profile_picture(user_id: int) -> None:
    conn = get_connection()
    init_db(conn)
    row = conn.execute("SELECT profile_picture FROM users WHERE id = ?", (user_id,)).fetchone()
    if row and row["profile_picture"]:
        path = Path(row["profile_picture"])
        if path.exists():
            path.unlink()
    conn.execute("UPDATE users SET profile_picture = NULL WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()


def delete_user(user_id: int) -> None:
    conn = get_connection()
    init_db(conn)
    conn.execute("DELETE FROM user_sessions WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM password_resets WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()


def list_users() -> pd.DataFrame:
    conn = get_connection()
    init_db(conn)
    df = pd.read_sql_query(
        "SELECT id, username, email, full_name, role, profile_picture, created_at FROM users ORDER BY id DESC",
        conn,
    )
    conn.close()
    return df


def sync_dataframe_to_db(df: pd.DataFrame, uploaded_by: int | None = None, source: str = "upload") -> int:
    conn = get_connection()
    init_db(conn)
    records = []
    for _, row in df.iterrows():
        records.append(
            (
                str(row.get("DATETIME", "")),
                str(row.get("MEDIA TYPE", "")),
                str(row.get("CONTENT TYPE", "")),
                str(row.get("KEYWORD", "")),
                int(row.get("FOLLOWERS", 0) or 0),
                int(row.get("VIEWS", 0) or 0),
                int(row.get("LIKES", 0) or 0),
                int(row.get("COMMENTS", 0) or 0),
                int(row.get("REPOSTS", 0) or 0),
                int(row.get("SHARES", 0) or 0),
                int(row.get("SAVED", 0) or 0),
                int(row.get("ENGAGEMENT", 0) or 0),
                float(row.get("ACCOUNT REACHED", 0) or 0),
                str(row.get("HASTAGS", "")),
                float(row.get("ER", 0) or 0),
                float(row.get("ERR", 0) or 0),
                int(row.get("YEAR", 0) or 0),
                int(row.get("MONTH", 0) or 0),
                int(row.get("DAY", 0) or 0),
                int(row.get("HOUR", 0) or 0),
                int(row.get("DAY_OF_WEEK", 0) or 0),
                int(row.get("IS_WEEKEND", 0) or 0),
                str(row.get("TIME_CATEGORY", "")),
                source,
                uploaded_by,
            )
        )
    conn.executemany(
        """
        INSERT INTO instagram_posts (
            datetime, media_type, content_type, keyword, followers,
            views, likes, comments, reposts, shares, saved, engagement,
            account_reached, hashtags, er, err, year, month, day, hour,
            day_of_week, is_weekend, time_category, source, uploaded_by
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        records,
    )
    conn.commit()
    conn.close()
    return len(records)


def load_posts_from_db() -> pd.DataFrame:
    conn = get_connection()
    init_db(conn)
    df = pd.read_sql_query("SELECT * FROM instagram_posts ORDER BY datetime", conn)
    conn.close()
    if df.empty:
        return df
    return df.rename(columns=COLUMN_MAP)


def list_posts(limit: int = 200) -> pd.DataFrame:
    conn = get_connection()
    init_db(conn)
    df = pd.read_sql_query(
        """
        SELECT id, datetime, media_type, content_type, keyword, likes, comments, engagement, er, source
        FROM instagram_posts
        ORDER BY datetime DESC
        LIMIT ?
        """,
        conn,
        params=(limit,),
    )
    conn.close()
    return df


def add_post(post: dict, uploaded_by: int | None = None, source: str = "manual") -> int:
    conn = get_connection()
    init_db(conn)
    conn.execute(
        """
        INSERT INTO instagram_posts (
            datetime, media_type, content_type, keyword, followers,
            views, likes, comments, reposts, shares, saved, engagement,
            account_reached, hashtags, er, err, year, month, day, hour,
            day_of_week, is_weekend, time_category, source, uploaded_by
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            post.get("datetime"),
            post.get("media_type"),
            post.get("content_type"),
            post.get("keyword"),
            int(post.get("followers", 0)),
            int(post.get("views", 0)),
            int(post.get("likes", 0)),
            int(post.get("comments", 0)),
            int(post.get("reposts", 0)),
            int(post.get("shares", 0)),
            int(post.get("saved", 0)),
            int(post.get("engagement", 0)),
            float(post.get("account_reached", 0)),
            post.get("hashtags", ""),
            float(post.get("er", 0)),
            float(post.get("err", 0)),
            int(post.get("year", 0)),
            int(post.get("month", 0)),
            int(post.get("day", 0)),
            int(post.get("hour", 0)),
            int(post.get("day_of_week", 0)),
            int(post.get("is_weekend", 0)),
            post.get("time_category", ""),
            source,
            uploaded_by,
        ),
    )
    conn.commit()
    row_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    return int(row_id)


def update_post(post_id: int, likes: int, comments: int, er: float, err: float) -> None:
    engagement = int(likes) + int(comments)
    conn = get_connection()
    init_db(conn)
    conn.execute(
        """
        UPDATE instagram_posts
        SET likes = ?, comments = ?, engagement = ?, er = ?, err = ?
        WHERE id = ?
        """,
        (likes, comments, engagement, er, err, post_id),
    )
    conn.commit()
    conn.close()


def delete_post(post_id: int) -> None:
    conn = get_connection()
    init_db(conn)
    conn.execute("DELETE FROM instagram_posts WHERE id = ?", (post_id,))
    conn.commit()
    conn.close()


def create_report_log(report_name: str, period: str, generated_by: int | None, file_type: str) -> None:
    conn = get_connection()
    init_db(conn)
    conn.execute(
        """
        INSERT INTO reports (report_name, period, generated_by, file_type)
        VALUES (?, ?, ?, ?)
        """,
        (report_name, period, generated_by, file_type),
    )
    conn.commit()
    conn.close()


def list_reports(limit: int = 100) -> pd.DataFrame:
    conn = get_connection()
    init_db(conn)
    df = pd.read_sql_query(
        """
        SELECT id, report_name, period, generated_by, file_type, created_at
        FROM reports
        ORDER BY created_at DESC
        LIMIT ?
        """,
        conn,
        params=(limit,),
    )
    conn.close()
    return df


def create_prediction_log(
    user_id: int | None,
    model_name: str,
    predicted_er: float | None,
    predicted_err: float | None,
    predicted_level: str | None,
    payload_json: str,
) -> None:
    conn = get_connection()
    init_db(conn)
    conn.execute(
        """
        INSERT INTO predictions (user_id, model_name, predicted_er, predicted_err, predicted_level, payload_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, model_name, predicted_er, predicted_err, predicted_level, payload_json),
    )
    conn.commit()
    conn.close()


def list_predictions(limit: int = 100) -> pd.DataFrame:
    conn = get_connection()
    init_db(conn)
    df = pd.read_sql_query(
        """
        SELECT id, user_id, model_name, predicted_er, predicted_err, predicted_level, created_at
        FROM predictions
        ORDER BY created_at DESC
        LIMIT ?
        """,
        conn,
        params=(limit,),
    )
    conn.close()
    return df


def save_sentiment_results(user_id: int | None, source_type: str, results: pd.DataFrame) -> int:
    conn = get_connection()
    init_db(conn)
    rows = [
        (user_id, source_type, str(r["comment"]), float(r["polarity"]), str(r["sentiment"]))
        for _, r in results.iterrows()
    ]
    conn.executemany(
        """
        INSERT INTO sentiment_history (user_id, source_type, comment, polarity, sentiment)
        VALUES (?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    count = len(rows)
    conn.close()
    return count


def list_sentiment_history(limit: int = 500) -> pd.DataFrame:
    conn = get_connection()
    init_db(conn)
    df = pd.read_sql_query(
        """
        SELECT id, user_id, source_type, comment, polarity, sentiment, created_at
        FROM sentiment_history
        ORDER BY created_at DESC
        LIMIT ?
        """,
        conn,
        params=(limit,),
    )
    conn.close()
    return df
