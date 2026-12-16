import hashlib

import streamlit as st

import ui_parts as components
import state as state
from services import generators
from services.pdf_loader import pdf_to_slides
from steps import STEP_BY_KEY, STEPS

st.set_page_config(page_title="講義台本作成システム", layout="wide")


@st.cache_data(show_spinner="PDFを読み込んでいます...")
def load_slides(pdf_bytes: bytes):
    return pdf_to_slides(pdf_bytes)


def run_job(slides):
    """ボタンで予約された処理を実行（エディタ描画の前に呼ぶ）"""
    job = st.session_state.pop("job", None)
    if job is None:
        return

    slide, step_key = job["slide"], job["step"]
    step = STEP_BY_KEY[step_key]
    img = slides[slide].full

    try:
        if job["type"] == "generate":
            missing = [
                STEP_BY_KEY[r].label
                for r in step.requires
                if not state.get_text(slide, r)
            ]
            if missing:
                st.warning(f"先に {'、'.join(missing)} を作成してください。")
                return
            texts = {s.key: state.get_text(slide, s.key) for s in STEPS}
            with st.spinner("生成しています..."):
                new_text = generators.generate(step_key, img, texts)
            state.clear_proposal(slide, step_key)
            state.set_text(slide, step_key, new_text)

        else:  # revise：台本は変えず、修正案だけ保存する
            current = state.get_text(slide, step_key)
            instruction = st.session_state.get(
                state.revise_key(slide, step_key), ""
            ).strip()
            if not current:
                st.warning("修正する台本がありません。先に生成してください。")
                return
            if not instruction:
                st.warning("修正指示を入力してください。")
                return
            state.save_text(slide, step_key, current)  # 編集中の内容を確定
            with st.spinner("修正案をつくっています..."):
                proposal = generators.revise(img, current, instruction)
            state.set_proposal(slide, step_key, proposal, instruction)
            st.session_state[state.revise_key(slide, step_key)] = ""

    except Exception as e:
        st.error(f"エラーが発生しました: {e}")


# ---------------- メイン ----------------
state.init()
components.inject_css()
components.header()

pdf_file = st.file_uploader("講義スライド（PDF）をアップロード", type=["pdf"])
if pdf_file is None:
    st.info("講義スライドのPDFをアップロードしてください。")
    st.stop()

pdf_bytes = pdf_file.getvalue()
signature = (pdf_file.name, hashlib.md5(pdf_bytes).hexdigest())
if signature != st.session_state["signature"]:
    state.reset(signature)

slides = load_slides(pdf_bytes)
selected = st.session_state["selected"]

left, right = st.columns([1.4, 3.4], gap="large")

with left:
    components.slide_list(slides)

with right:
    run_job(slides)  # 画面を描く前に実行する

    step_key = state.get_step(selected)
    reviewing = state.get_proposal(selected, step_key) is not None

    components.stepper(selected)
    components.step_header(selected, step_key, show_generate=not reviewing)

    if reviewing:
        components.compare_view(selected, step_key)
        components.review_actions(selected, step_key)
    else:
        components.script_editor(selected, step_key)
        components.revision_box(selected, step_key)
        components.edit_actions(selected, step_key)