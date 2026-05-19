from __future__ import annotations

import streamlit as st

from job_webui import main
from user_data_storage import Credentials, credentials, storage_file, write_credentials


def _rerun() -> None:
    if hasattr(st, "rerun"):
        st.rerun()
    else:
        st.experimental_rerun()


def _init_session() -> None:
    st.session_state.setdefault("logged_in", False)
    st.session_state.setdefault("admin", False)
    st.session_state.setdefault("usname", "")


def login_page() -> None:
    with st.form("login_form"):
        st.title("登录")
        username = st.text_input("用户名", value="")
        password = st.text_input("密码", value="", type="password")
        submit = st.form_submit_button("登录")

        if submit:
            user_cred = credentials.get(username)
            if user_cred and user_cred.password == password:
                st.success("登录成功")
                st.session_state.logged_in = True
                st.session_state.admin = user_cred.is_admin
                st.session_state.usname = username
                _rerun()
            else:
                st.error("用户名或密码错误，请重新输入。")


def register_page() -> None:
    with st.form("register_form"):
        st.title("注册")
        new_username = st.text_input("设置用户名", value="")
        new_password = st.text_input("设置密码", value="", type="password")
        register_submit = st.form_submit_button("注册")

        if register_submit:
            if not new_username or not new_password:
                st.error("用户名和密码不能为空。")
            elif new_username in credentials:
                st.error("用户名已存在，请使用其他用户名。")
            else:
                credentials[new_username] = Credentials(new_username, new_password, False)
                write_credentials(storage_file, credentials)
                st.success(f"用户 {new_username} 注册成功，请登录。")
                _rerun()


if __name__ == "__main__":
    _init_session()
    if not st.session_state.logged_in:
        st.sidebar.title("导航")
        app_mode = st.sidebar.selectbox("选择操作", ["登录", "注册"])
        if app_mode == "登录":
            login_page()
        else:
            register_page()
    else:
        main(st.session_state.admin, st.session_state.usname)
