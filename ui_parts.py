"""UI部品（状態の読み書きとジョブの予約だけ。API呼び出しはしない）"""
import streamlit as st

import state
from steps import STEPS, STEP_BY_KEY


def _select(i: int):
    st.session_state["selected"] = i


def slide_list(thumbs):
    """左：スライド一覧"""
    st.subheader("スライド一覧")
    selected = st.session_state["selected"]
    for i, thumb in enumerate(thumbs):
        with st.container(border=True):
            st.image(thumb, use_container_width=True)
            st.button(
                f"スライド{i + 1}",
                key=f"slide_btn_{i}",
                on_click=_select,
                args=(i,),
                type="primary" if i == selected else "secondary",
                use_container_width=True,
            )
            st.caption(state.status(i))


def slide_viewer(img, index: int):
    """選択中スライドの表示"""
    st.subheader(f"スライド{index + 1}｜講義台本")
    st.image(img, width=400)


def step_selector() -> str:
    """生成ステップの切り替え。選択中のstep keyを返す"""
    return st.radio(
        "生成ステップ",
        options=[s.key for s in STEPS],
        format_func=lambda k: STEP_BY_KEY[k].label,
        horizontal=True,
        key="current_step",
    )


def generate_button(slide: int, step_key: str):
    step = STEP_BY_KEY[step_key]
    st.button(
        step.button,
        key=f"gen_{slide}_{step_key}",
        on_click=state.queue_job,
        args=({"type": "generate", "slide": slide, "step": step_key},),
    )


def script_editor(slide: int, step_key: str):
    """台本の編集エリア（直接編集可能）"""
    key = state.editor_key(slide, step_key)
    if key not in st.session_state:
        st.session_state[key] = st.session_state["texts"].get((slide, step_key), "")

    st.text_area(
        "台本編集エリア",
        key=key,
        height=320,
        on_change=state.sync_from_editor,
        args=(slide, step_key),
        placeholder="ここに生成された台本が表示されます。直接編集もできます。",
    )


def revision_box(slide: int, step_key: str):
    """AIへの修正指示"""
    key = state.revise_key(slide, step_key)
    st.text_input("AIへの修正指示", key=key, placeholder="修正したい内容を入力...")
    st.button(
        "修正を反映",
        key=f"rev_{slide}_{step_key}",
        on_click=state.queue_job,
        args=({"type": "revise", "slide": slide, "step": step_key},),
    )