import secrets
from datetime import datetime, timedelta

import streamlit as st

from src.database import create_session, delete_session, get_user_by_session

_COOKIE_KEY = "ig_session"


def _cookie_manager():
    """Return a single CookieManager instance stored in session_state."""
    if "cookie_manager" not in st.session_state:
        try:
            from extra_streamlit_components import CookieManager
            st.session_state.cookie_manager = CookieManager(
                key="ig_cookie_manager_v1"
            )
        except ImportError:
            st.session_state.cookie_manager = None

    return st.session_state.cookie_manager


def _read_cookie_token():
    cm = _cookie_manager()
    if cm is None:
        return None
    return cm.get(cookie=_COOKIE_KEY)


def init_cookie_manager():
    _cookie_manager()


def persist_login(user: dict):
    token = secrets.token_urlsafe(32)
    expires = datetime.utcnow() + timedelta(days=30)

    create_session(user["id"], token, expires.isoformat())

    st.session_state["user"] = user
    st.session_state["session_token"] = token

    cm = _cookie_manager()
    if cm:
        cm.set(
            _COOKIE_KEY,
            token,
            expires_at=expires,
            key="cookie_set_session",
        )

    return token


def restore_login():
    if "user" in st.session_state:
        return st.session_state["user"]

    token = st.session_state.get("session_token")

    if token is None:
        token = _read_cookie_token()

    if not token:
        return None

    user = get_user_by_session(token)

    if user:
        st.session_state["user"] = user
        st.session_state["session_token"] = token

    return user


def clear_login():
    token = st.session_state.get("session_token")

    if token is None:
        token = _read_cookie_token()

    if token:
        delete_session(token)

    st.session_state.pop("user", None)
    st.session_state.pop("session_token", None)

    cm = _cookie_manager()

    if cm:
        cm.delete(
            _COOKIE_KEY,
            key="cookie_del_session",
        )