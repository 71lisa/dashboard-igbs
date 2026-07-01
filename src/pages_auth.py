import streamlit as st

from src.auth_validators import password_errors, valid_email
from src.database import authenticate_user, create_password_reset, create_user, reset_password_with_token, user_exists_by_email
from src.email_service import send_reset_email
from src.session_manager import persist_login
from src.ui_components import auth_card_close, auth_card_open, clearable_input, inject_auth_css, password_rules_ui


def render_auth():
    inject_auth_css()
    if "auth_mode" not in st.session_state:
        st.session_state.auth_mode = "login"

    reset_token = st.query_params.get("reset_token")
    if reset_token:
        st.session_state.auth_mode = "forgot_reset"

    _, center, _ = st.columns([1, 1.2, 1])
    with center:
        auth_card_open()
        mode = st.session_state.auth_mode
        if mode == "login":
            _render_login()
        elif mode == "register":
            _render_register()
        elif mode == "forgot":
            _render_forgot_request()
        elif mode == "forgot_reset":
            _render_forgot_reset(reset_token or "")
        auth_card_close()


def _render_login():
    st.markdown('<div class="auth-title">Welcome Back!</div>', unsafe_allow_html=True)
    st.markdown('<div class="auth-sub">Sign in to continue</div>', unsafe_allow_html=True)

    email = clearable_input("Email", "login_email", icon="📧", placeholder="Masukkan email", required=True)
    password = clearable_input(
        "Password", "login_password", icon="🔒", placeholder="Masukkan password", required=True, input_type="password"
    )

    if st.button("Login", type="primary", use_container_width=True):
        if not email or not password:
            st.error("Email dan password wajib diisi.")
        elif not valid_email(email):
            st.error("Format email harus mengandung @ dan diakhiri .com")
        elif not user_exists_by_email(email):
            st.error("Akun belum terdaftar. Silakan Register terlebih dahulu.")
        else:
            user = authenticate_user(email, password)
            if user:
                persist_login(user)
                st.rerun()
            else:
                st.error("Email atau password salah.")

    if st.button("Lupa password?", use_container_width=True):
        st.session_state.auth_mode = "forgot"
        st.rerun()

    st.markdown("---")
    if st.button("Don't have an account? Register", use_container_width=True):
        st.session_state.auth_mode = "register"
        st.rerun()


def _render_register():
    st.markdown('<div class="auth-title">Welcome</div>', unsafe_allow_html=True)
    st.markdown('<div class="auth-sub">Register now, it\'s free!</div>', unsafe_allow_html=True)

    username = clearable_input("Username", "reg_username", icon="👤", placeholder="Username", required=True)
    full_name = clearable_input("Nama Lengkap", "reg_fullname", icon="📝", placeholder="Nama lengkap", required=True)
    email = clearable_input("Email", "reg_email", icon="📧", placeholder="email@domain.com", required=True)
    password = clearable_input(
        "Password", "reg_password", icon="🔒", placeholder="Password", required=True, input_type="password"
    )
    password2 = clearable_input(
        "Ulangi Password", "reg_password2", icon="🔐", placeholder="Ulangi password", required=True, input_type="password"
    )

    st.caption("Ketentuan password:")
    password_rules_ui(password)

    if st.button("Get Started", type="primary", use_container_width=True):
        if not all([username, full_name, email, password, password2]):
            st.error("Semua kolom wajib diisi.")
        elif not valid_email(email):
            st.error("Format email harus mengandung @ dan diakhiri .com")
        elif password != password2:
            st.error("Konfirmasi password tidak cocok.")
        elif password_errors(password):
            st.error("Password belum memenuhi seluruh kriteria.")
        else:
            ok, msg = create_user(username, email, full_name, password, role="user")
            if ok:
                st.success("Registrasi berhasil. Silakan login.")
                st.session_state.auth_mode = "login"
                st.rerun()
            else:
                st.error(msg)

    if st.button("Already a member? Login", use_container_width=True):
        st.session_state.auth_mode = "login"
        st.rerun()


def _render_forgot_request():
    st.markdown('<div class="auth-title">Forgot Password</div>', unsafe_allow_html=True)
    st.markdown('<div class="auth-sub">Masukkan email terdaftar</div>', unsafe_allow_html=True)

    email = clearable_input("Email", "forgot_email", icon="📧", placeholder="email@domain.com", required=True)
    if st.button("Kirim Email Reset", type="primary", use_container_width=True):
        if not valid_email(email):
            st.error("Format email harus mengandung @ dan diakhiri .com")
        elif not user_exists_by_email(email):
            st.error("Email tidak terdaftar.")
        else:
            ok, msg, token = create_password_reset(email)
            if not ok:
                st.error(msg)
            else:
                sent, info = send_reset_email(email, token)
                st.session_state["reset_token_pending"] = token
                st.session_state["reset_email"] = email
                if sent:
                    st.success(info)
                else:
                    st.warning(info)
                st.info("Lanjutkan ke form reset password di bawah atau buka link dari email.")
                st.session_state.auth_mode = "forgot_reset"
                st.query_params["reset_token"] = token
                st.rerun()

    if st.button("Kembali ke Login", use_container_width=True):
        st.session_state.auth_mode = "login"
        st.rerun()


def _render_forgot_reset(token: str):
    st.markdown('<div class="auth-title">Reset Password</div>', unsafe_allow_html=True)
    st.markdown('<div class="auth-sub">Masukkan token dari email dan password baru</div>', unsafe_allow_html=True)

    pending = st.session_state.get("reset_token_pending") or token
    if pending and "field_reset_token_field" not in st.session_state:
        st.session_state["field_reset_token_field"] = pending

    token_val = clearable_input("Token Reset", "reset_token_field", placeholder="Token dari email", required=True)
    new_pass = clearable_input("Password Baru", "reset_pass", icon="🔒", input_type="password", required=True)
    new_pass2 = clearable_input("Ulangi Password Baru", "reset_pass2", icon="🔐", input_type="password", required=True)
    password_rules_ui(new_pass)

    if st.button("Simpan Password Baru", type="primary", use_container_width=True):
        if new_pass != new_pass2:
            st.error("Konfirmasi password tidak cocok.")
        elif password_errors(new_pass):
            st.error("Password belum memenuhi kriteria.")
        else:
            ok, msg = reset_password_with_token(token_val, new_pass)
            if ok:
                st.success(msg)
                st.session_state.auth_mode = "login"
                st.query_params.clear()
                st.rerun()
            else:
                st.error(msg)

    if st.button("Kembali ke Login", use_container_width=True):
        st.session_state.auth_mode = "login"
        st.rerun()
