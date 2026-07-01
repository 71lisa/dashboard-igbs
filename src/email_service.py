import os
import smtplib
from email.mime.text import MIMEText


def _smtp_config() -> dict:
    cfg = {
        "host": os.getenv("SMTP_HOST", ""),
        "port": int(os.getenv("SMTP_PORT", "587")),
        "user": os.getenv("SMTP_USER", ""),
        "password": os.getenv("SMTP_PASS", ""),
        "from_email": os.getenv("SMTP_FROM", ""),
        "base_url": os.getenv("APP_BASE_URL", "http://localhost:8501"),
    }
    try:
        import streamlit as st
        if hasattr(st, "secrets"):
            smtp = st.secrets.get("smtp", {})
            if smtp:
                cfg["host"] = smtp.get("host", cfg["host"])
                cfg["port"] = int(smtp.get("port", cfg["port"]))
                cfg["user"] = smtp.get("user", cfg["user"])
                cfg["password"] = smtp.get("password", cfg["password"])
                cfg["from_email"] = smtp.get("from_email", cfg["from_email"] or cfg["user"])
            app_cfg = st.secrets.get("app", {})
            if app_cfg.get("base_url"):
                cfg["base_url"] = app_cfg["base_url"]
    except Exception:
        pass
    if not cfg["from_email"]:
        cfg["from_email"] = cfg["user"]
    return cfg


def send_reset_email(to_email: str, reset_token: str, base_url: str | None = None) -> tuple[bool, str]:
    cfg = _smtp_config()
    base_url = base_url or cfg["base_url"]
    reset_link = f"{base_url}?reset_token={reset_token}"
    subject = "Reset Password - Instagram Analytics Dashboard"
    body = (
        f"Halo,\n\n"
        f"Kami menerima permintaan reset password akun Anda.\n"
        f"Gunakan token berikut di halaman Forgot Password:\n\n"
        f"{reset_token}\n\n"
        f"Atau buka link:\n{reset_link}\n\n"
        f"Token berlaku 1 jam.\n"
    )

    if not cfg["host"] or not cfg["user"] or not cfg["password"]:
        return False, (
            "SMTP belum dikonfigurasi. Buat file `.streamlit/secrets.toml` "
            "(lihat secrets.toml.example) atau set SMTP_HOST, SMTP_USER, SMTP_PASS. "
            f"Token reset (mode dev): {reset_token}"
        )

    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = cfg["from_email"]
        msg["To"] = to_email
        with smtplib.SMTP(cfg["host"], cfg["port"]) as server:
            server.starttls()
            server.login(cfg["user"], cfg["password"])
            server.sendmail(cfg["from_email"], [to_email], msg.as_string())
        return True, f"Email reset password telah dikirim ke {to_email}."
    except Exception as exc:
        return False, f"Gagal mengirim email: {exc}"
