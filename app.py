import hashlib

import streamlit as st

import ui_parts as components
import state
from services import generators
from services.pdf_loader import pdf_to_slides
from steps import STEP_BY_KEY, STEPS

st.set_page_config(page_title="講義台本作成システム", layout="wide")


@st.cache_data(show_spinner="PDFを読み込んでいます...")
def load_slides(pdf_bytes: bytes):
    return pdf_to_slides(pdf_bytes)


def _missing_steps(slide: int, step) -> list:
    return [
        STEP_BY_KEY[r].label for r in step.requires if not state.get_text(slide, r)
    ]


def run_job(slides):
    """ボタンで予約された処理を実行（画面を描く前に呼ぶ）"""
    job = st.session_state.pop("job", None)
    if job is None:
        return

    slide, step_key = job["slide"], job["step"]
    step = STEP_BY_KEY[step_key]
    img = slides[slide].full

    try:
        if job["type"] == "generate":
            missing = _missing_steps(slide, step)
            if missing:
                st.warning(f"先に {'、'.join(missing)} を作成してください。")
                return
            texts = {s.key: state.get_text(slide, s.key) for s in STEPS}
            conds = state.get_conditions(slide)  # ①の最初に入力した条件
            context = None
            if step_key == "script1":  # つながったスライド：前の台本・後ろの画像
                prev_idx, next_idx = state.context_slides(slide)
                todo = [i for i in prev_idx if not state.get_text(i, "script1")]
                if todo:
                    names = "、".join(f"{i + 1}枚目" for i in todo)
                    st.warning(f"先に {names} の{step.label}を作成してください。")
                    return
                if prev_idx or next_idx:
                    context = {
                        "cur": slide + 1,
                        "prev": [(i + 1, state.get_text(i, "script1")) for i in prev_idx],
                        "next": [i + 1 for i in next_idx],
                        "next_imgs": [slides[i].full for i in next_idx],
                    }
            with st.spinner("生成しています..."):
                if step.kind == "pairs":  # ②：質問と補足の組
                    topics = generators.generate_supplements(img, texts["script1"], conds)
                    state.push_history(slide, step_key)
                    state.set_supplements(slide, topics)
                else:  # ①③：文章
                    new_text = generators.generate(step_key, img, texts, conds, context)
                    state.push_history(slide, step_key)
                    state.clear_proposal(slide, step_key)
                    state.set_text(slide, step_key, new_text)
                    if step_key == "script1":
                        state.remember_context(slide)

        elif job["type"] == "add_pair":  # ②：トピックに1組追加（先生の意見を反映）
            missing = _missing_steps(slide, step)
            if missing:
                st.warning(f"先に {'、'.join(missing)} を作成してください。")
                return
            topics = state.get_supplements(slide)
            ti = job["topic"]
            if not (0 <= ti < len(topics)):
                return
            hint = st.session_state.get(state.hint_key(slide, ti), "").strip()
            with st.spinner("質問と補足を追加しています..."):
                new_pair = generators.generate_extra_pair(
                    img,
                    state.get_text(slide, "script1"),
                    topics[ti],
                    hint,
                    state.get_conditions(slide),
                )
            state.push_history(slide, step_key)
            state.append_pair(slide, ti, new_pair)
            state.close_add(slide, ti)

        elif job["type"] == "rewrite_pairs":  # ②：前提を直して、全体を書き換える
            missing = _missing_steps(slide, step)
            if missing:
                st.warning(f"先に {'、'.join(missing)} を作成してください。")
                return
            premise = job.get("premise", "").strip()
            if not premise:
                st.warning("前提を入力してください。")
                return
            state.sync_pairs_from_widgets(slide)  # 編集中の文面を取り込む
            topics = state.get_supplements(slide)
            if not topics:
                st.warning("書き換える質問と補足がありません。先に生成してください。")
                return
            with st.spinner("前提に合わせて、すべての質問と補足を書き換えています..."):
                new_topics = generators.rewrite_with_premise(
                    img,
                    state.get_text(slide, "script1"),
                    topics,
                    premise,
                    state.get_conditions(slide),
                )
            state.push_history(slide, step_key)
            if job.get("carry"):
                state.add_premise(slide, premise)
            state.replace_supplements(slide, new_topics)
            state.close_premise(slide)

        else:  # revise（①③）：台本は変えず、修正案だけ保存する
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
st.session_state["n_slides"] = len(slides)  # 保存ボタン用
st.session_state["pdf_name"] = pdf_file.name
selected = st.session_state["selected"]

left, right = st.columns([1.4, 3.4], gap="large")

with left:
    components.slide_list(slides)

with right:
    run_job(slides)  # 画面を描く前に実行する

    step_key = state.get_step(selected)
    step = STEP_BY_KEY[step_key]
    reviewing = state.get_proposal(selected, step_key) is not None

    # ①は、台本ができるまで「条件の入力」画面を出す
    in_setup = (
        step.setup and step.kind == "text" and not state.get_text(selected, step_key)
    )

    components.stepper(selected)
    mode = components.step_header(
        selected, step_key, show_generate=not (reviewing or in_setup)
    )
    if not reviewing:
        components.guide(selected, step_key, setup_phase=in_setup)
        if step_key == "script1":
            components.group_banner(selected)

    if in_setup:  # ①：条件の入力
        components.setup_form(selected, step_key)
    elif step.kind == "pairs":  # ②：カード
        components.pairs_view(selected)
        components.edit_actions(selected, step_key)
    elif reviewing:  # ①③：修正案の比較
        components.compare_view(selected, step_key)
        components.review_actions(selected, step_key)
    else:  # ①③：編集
        if mode == "チャット":
            components.chat_view(selected, step_key)
        else:
            components.script_editor(selected, step_key)
        components.revision_box(selected, step_key)
        components.edit_actions(selected, step_key)
