import streamlit as st

from src.auth_validators import PASSWORD_RULES, password_errors

GLOBAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&display=swap');
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }

.main-header {
    background: linear-gradient(135deg, #833AB4 0%, #E1306C 45%, #F77737 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-size: 2rem;
    font-weight: 700;
    margin-bottom: 0.2rem;
}
.sub-header {
    color: var(--text-color, #64748b);
    font-size: 0.95rem;
    margin-bottom: 1.5rem;
    opacity: 0.9;
}
div[data-testid="stMetric"] {
    background: var(--secondary-background-color, #f8fafc);
    border: 1px solid rgba(148,163,184,0.35);
    border-radius: 12px;
    padding: 0.75rem 1rem;
}
.rec-card {
    background: var(--secondary-background-color, #ffffff);
    color: var(--text-color, #1e293b);
    border-left: 4px solid #E1306C;
    padding: 1rem 1.25rem;
    border-radius: 8px;
    margin-bottom: 0.85rem;
    box-shadow: 0 1px 4px rgba(0,0,0,0.08);
    line-height: 1.5;
}
.rec-card strong, .rec-card b, .rec-card em { color: inherit; }
.chart-insight {
    background: var(--secondary-background-color, #f8fafc);
    border-left: 4px solid #d17c84;
    padding: 0.75rem 1rem;
    border-radius: 8px;
    color: var(--text-color, #334155);
    font-size: 0.92rem;
    margin-top: 0.35rem;
    margin-bottom: 1rem;
}
.sidebar-watermark {
    margin-top: 2rem;
    font-size: 0.72rem;
    color: #94a3b8;
    text-align: center;
}

/* Auth layout */
.auth-outer {
    display: flex;
    justify-content: center;
    align-items: flex-start;
    min-height: 70vh;
    padding: 2rem 1rem;
    background: linear-gradient(135deg, #7b6fd6 0%, #d17c84 55%, #f3b6c3 100%);
    border-radius: 18px;
}
.auth-card-wrap {
    width: 100%;
    max-width: 420px;
}
.auth-card {
    background: #ffffff;
    border-radius: 22px;
    padding: 1.5rem 1.8rem 2rem;
    box-shadow: 0 12px 30px rgba(44,47,72,0.18);
}
.auth-header {
    background: #2c2f48;
    color: #fff;
    border-radius: 16px 16px 0 0;
    margin: -1.5rem -1.8rem 1.2rem;
    padding: 1rem 1.2rem;
    text-align: center;
    font-weight: 700;
}
.auth-title { font-size: 1.5rem; font-weight: 700; color: #2c2f48; text-align: center; }
.auth-sub { color: #6b7280; text-align: center; margin-bottom: 1rem; font-size: 0.9rem; }
.required-star { color: #ef4444; font-weight: 700; }
.auth-field-label { font-size: 0.88rem; margin-bottom: 0.15rem; color: #374151; }

/* Dark mode overrides */
@media (prefers-color-scheme: dark) {
    .main-header {
        -webkit-text-fill-color: #f472b6;
        background: none;
    }
}
[data-theme="dark"] .main-header {
    -webkit-text-fill-color: #f472b6;
    background: none;
}
[data-theme="dark"] .auth-card {
    background: #1e293b;
}
[data-theme="dark"] .auth-title { color: #f1f5f9; }
[data-theme="dark"] .auth-sub { color: #94a3b8; }
[data-theme="dark"] .auth-field-label { color: #e2e8f0; }
</style>
"""


def inject_global_css():
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


def inject_auth_css():
    inject_global_css()


def clearable_input(
    label: str,
    key: str,
    *,
    icon: str = "",
    placeholder: str = "",
    required: bool = False,
    input_type: str = "default",
) -> str:
    req = '<span class="required-star">*</span>' if required else ""
    st.markdown(f'<div class="auth-field-label">{icon} {label} {req}</div>', unsafe_allow_html=True)
    field_key = f"field_{key}"
    clear_key = f"clear_{key}"

    if st.session_state.get(clear_key):
        st.session_state[field_key] = ""
        st.session_state[clear_key] = False

    c1, c2 = st.columns([10, 1])
    with c1:
        kwargs = dict(key=field_key, placeholder=placeholder, label_visibility="collapsed", label=label)
        if input_type == "password":
            kwargs["type"] = "password"
        value = st.text_input(**kwargs)
    with c2:
        st.markdown("<div style='margin-top:0.4rem'></div>", unsafe_allow_html=True)
        if value and st.button("✕", key=clear_key, help="Hapus isian"):
            st.session_state[clear_key] = True
            st.rerun()
    return (value or "").strip()


def clearable_text_area(label: str, key: str, *, height: int = 150, placeholder: str = "") -> str:
    field_key = f"sentiment_{key}"
    clear_key = f"clear_{key}"

    if st.session_state.get(clear_key):
        st.session_state[field_key] = ""
        st.session_state[clear_key] = False
        st.rerun()

    c1, c2 = st.columns([10, 1])
    with c1:
        value = st.text_area(label, key=field_key, height=height, placeholder=placeholder)
    with c2:
        st.markdown("<div style='margin-top:0.4rem'></div>", unsafe_allow_html=True)
        if value and st.button("✕", key=clear_key, help="Hapus teks"):
            st.session_state[clear_key] = True
    return value or ""


def password_rules_ui(password: str):
    for rule in PASSWORD_RULES:
        ok = rule not in password_errors(password)
        mark = "✅" if ok else "⬜"
        st.markdown(f"{mark} {rule}")


def show_chart(fig, explanation: str):
    st.plotly_chart(fig, use_container_width=True)
    st.markdown(f'<div class="chart-insight">{explanation}</div>', unsafe_allow_html=True)


def auth_card_open(title: str = "IG ANALYTICS"):
    st.markdown(
        f"""
        <div class="auth-header">📊 {title}</div>
        """,
        unsafe_allow_html=True,
    )


def auth_card_close():
    st.markdown("</div></div></div>", unsafe_allow_html=True)
