from pathlib import Path

import streamlit as st

from src.auth_validators import password_errors, valid_email
from src.database import (
    delete_profile_picture,
    delete_user,
    get_user_by_id,
    list_users,
    update_profile_picture,
    update_user_profile,
)
from src.ui_components import clearable_input


def render_profile(user: dict):
    st.markdown('<p class="main-header">Profile</p>', unsafe_allow_html=True)
    profile = get_user_by_id(user["id"]) or user

    c1, c2 = st.columns([1, 2])
    with c1:
        pic_path = profile.get("profile_picture")
        if pic_path and Path(pic_path).exists():
            st.image(pic_path, width=180)
            if st.button("🗑️ Hapus foto profil", help="Hapus foto profil"):
                delete_profile_picture(user["id"])
                st.success("Foto profil dihapus.")
                st.rerun()
        else:
            st.info("Belum ada foto profil.")
        uploaded = st.file_uploader("Ganti foto profil", type=["png", "jpg", "jpeg"])
        if uploaded and st.button("Simpan Foto"):
            ext = uploaded.name.split(".")[-1].lower()
            update_profile_picture(user["id"], uploaded.getvalue(), ext)
            st.success("Foto profil diperbarui.")
            st.rerun()

    with c2:
        st.subheader("Informasi Akun")
        st.write(f"**Nama:** {profile.get('full_name', '-')}")
        st.write(f"**Username:** {profile.get('username', '-')}")
        st.write(f"**Email:** {profile.get('email', '-')}")
        st.write(f"**Role:** {profile.get('role', '-')}")
        st.write(f"**Bergabung:** {profile.get('created_at', '-')}")

    st.divider()
    st.subheader("Edit Profil")
    st.caption("Centang field yang ingin diubah, lalu isi nilai baru. Verifikasi password wajib.")

    edit_name = st.checkbox("Edit nama lengkap")
    edit_username = st.checkbox("Edit username")
    edit_email = st.checkbox("Edit email")
    edit_password = st.checkbox("Edit password")

    new_name = clearable_input("Nama lengkap baru", "prof_edit_name", icon="📝", placeholder="Nama lengkap") if edit_name else None
    new_username = clearable_input("Username baru", "prof_edit_username", icon="👤", placeholder="Username") if edit_username else None
    new_email = clearable_input("Email baru", "prof_edit_email", icon="📧", placeholder="email@domain.com") if edit_email else None
    new_password = clearable_input("Password baru", "prof_edit_newpass", icon="🔒", input_type="password") if edit_password else None
    new_password2 = clearable_input("Ulangi password baru", "prof_edit_newpass2", icon="🔐", input_type="password") if edit_password else None
    verify_pass = clearable_input("Password verifikasi", "prof_edit_verify", icon="🔒", input_type="password", required=True)

    if edit_password and new_password:
        from src.ui_components import password_rules_ui
        password_rules_ui(new_password)

    if st.button("Simpan Perubahan", type="primary"):
        if not verify_pass:
            st.error("Password verifikasi wajib diisi.")
        elif edit_email and new_email and not valid_email(new_email):
            st.error("Format email harus mengandung @ dan diakhiri .com")
        elif edit_password and (not new_password or password_errors(new_password)):
            st.error("Password baru belum memenuhi kriteria.")
        elif edit_password and new_password != new_password2:
            st.error("Konfirmasi password baru tidak cocok.")
        elif not any([edit_name, edit_username, edit_email, edit_password]):
            st.warning("Pilih minimal satu field untuk diedit.")
        else:
            ok, msg = update_user_profile(
                user["id"],
                verify_pass,
                full_name=new_name if edit_name else None,
                username=new_username if edit_username else None,
                email=new_email if edit_email else None,
                new_password=new_password if edit_password else None,
            )
            if ok:
                st.session_state["user"] = get_user_by_id(user["id"])
                st.success("Profil berhasil diperbarui.")
                st.rerun()
            else:
                st.error("Profil gagal diperbarui.")

    if user["role"] == "admin":
        st.divider()
        st.subheader("Kelola Users (Admin)")
        st.dataframe(list_users(), hide_index=True, use_container_width=True)
        del_user_id = st.number_input("ID user untuk dihapus", min_value=1, step=1)
        if st.button("Hapus Akun User", type="secondary"):
            if int(del_user_id) == user["id"]:
                st.error("Tidak dapat menghapus akun sendiri.")
            else:
                delete_user(int(del_user_id))
                st.warning("Akun user dihapus.")
                st.rerun()
