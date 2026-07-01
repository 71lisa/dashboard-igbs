"""App-wide session helpers: refresh detection, scroll-to-top, draft cleanup."""

import streamlit as st

DRAFT_PREFIXES = ("field_", "sentiment_", "prof_edit_", "upload_")


def init_app_state():
    """On browser refresh session_state is empty; mark load and scroll to top."""
    if "_app_boot" not in st.session_state:
        st.session_state._app_boot = True
        st.session_state._scroll_top = True
        _clear_draft_keys()
    if st.session_state.pop("_scroll_top", False):
        st.markdown(
            """
            <script>window.scrollTo({top: 0, behavior: 'instant'});</script>
            """,
            unsafe_allow_html=True,
        )


def _clear_draft_keys():
    for key in list(st.session_state.keys()):
        if any(key.startswith(p) for p in DRAFT_PREFIXES):
            del st.session_state[key]


def clear_draft_key(key: str):
    field = f"field_{key}"
    if field in st.session_state:
        st.session_state[field] = ""


def persist_page(page: str):
    st.session_state["current_page"] = page
    try:
        from src.session_manager import _cookie_manager
        cm = _cookie_manager()
        if cm is not None:
            cm.set("ig_page", page, key="cookie_set_page")
    except Exception:
        pass


def get_persisted_page(default: str) -> str:
    page = st.session_state.get("current_page")
    if page:
        return page
    try:
        from src.session_manager import _cookie_manager
        cm = _cookie_manager()
        if cm is not None:
            cookie_page = cm.get(cookie="ig_page")
            if cookie_page:
                return cookie_page
    except Exception:
        pass
    return default
