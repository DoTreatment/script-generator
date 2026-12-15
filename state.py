"""session_stateのラッパー

注意: text_areaのkeyは、描画されない回に session_state から消える。
そのため本文は st.session_state["texts"] にも保存しておく。
"""
import streamlit as st

from steps import STEPS


def init():
    st.session_state.setdefault("texts", {})  # {(slide, step_key): str}
    st.session_state.setdefault("signature", None)
    st.session_state.setdefault("selected", 0)
    st.session_state.setdefault("current_step", STEPS[0].key)


def reset(signature):
    """PDFが変わったら全部初期化"""
    st.session_state["texts"] = {}
    st.session_state["selected"] = 0
    st.session_state["signature"] = signature
    for k in list(st.session_state.keys()):
        if k.startswith(("editor_", "revise_")):
            del st.session_state[k]


def editor_key(slide: int, step_key: str) -> str:
    return f"editor_{slide}_{step_key}"


def revise_key(slide: int, step_key: str) -> str:
    return f"revise_{slide}_{step_key}"


def get_text(slide: int, step_key: str) -> str:
    # 編集中の最新値（widget）を優先、なければ保存済みの値
    k = editor_key(slide, step_key)
    if k in st.session_state:
        return st.session_state[k]
    return st.session_state["texts"].get((slide, step_key), "")


def set_text(slide: int, step_key: str, text: str):
    """保存 + エディタにも反映（エディタ描画前に呼ぶこと）"""
    st.session_state["texts"][(slide, step_key)] = text
    st.session_state[editor_key(slide, step_key)] = text


def sync_from_editor(slide: int, step_key: str):
    """text_area の on_change 用"""
    st.session_state["texts"][(slide, step_key)] = st.session_state[
        editor_key(slide, step_key)
    ]


def status(slide: int) -> str:
    if slide == st.session_state["selected"]:
        return "編集中"
    if any(get_text(slide, s.key) for s in STEPS):
        return "作成済み"
    return "未作成"


def queue_job(job: dict):
    """ボタンのon_clickから呼ぶ。実処理は app.py の run_job で行う"""
    st.session_state["job"] = job