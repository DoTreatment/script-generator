import hashlib

import streamlit as st

import ui_parts as components
print(components.__file__)
import state
from services import generators
from services.pdf_loader import pdf_to_images
from steps import STEP_BY_KEY, STEPS

st.set_page_config(page_title="講義台本作成システム", layout="wide")


@st.cache_data(show_spinner="PDFを読み込んでいます...")
def load_slides(pdf_bytes: bytes):
    return pdf_to_images(pdf_bytes)


def run_job(slides):
    """ボタンで予約された処理を実行（エディタ描画の前に呼ぶ）"""
    job = st.session_state.pop("job", None)
    if job is None:
        return

    slide, step_key = job["slide"], job["step"]
    step = STEP_BY_KEY[step_key]
    img = slides[slide][0]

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

        else:  # revise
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
            with st.spinner("修正しています..."):
                new_text = generators.revise(img, current, instruction)
            st.session_state[state.revise_key(slide, step_key)] = ""

        state.set_text(slide, step_key, new_text)

    except Exception as e:
        st.error(f"エラーが発生しました: {e}")


# ---------------- メイン ----------------
state.init()
st.title("講義台本作成システム")

pdf_file = st.file_uploader("講義スライド（PDF）をアップロード", type=["pdf"])
if pdf_file is None:
    st.info("講義スライドのPDFをアップロードしてください。")
    st.stop()

pdf_bytes = pdf_file.getvalue()
signature = (pdf_file.name, hashlib.md5(pdf_bytes).hexdigest())
if signature != st.session_state["signature"]:
    state.reset(signature)

slides = load_slides(pdf_bytes)
thumbs = [t for _, t in slides]
selected = st.session_state["selected"]

left, right = st.columns([1, 6])

with left:
    components.slide_list(thumbs)

with right:
    components.slide_viewer(slides[selected][0], selected)
    st.divider()

    step_key = components.step_selector()
    components.generate_button(selected, step_key)

    run_job(slides)  # エディタより前に実行する

    components.script_editor(selected, step_key)
    components.revision_box(selected, step_key)