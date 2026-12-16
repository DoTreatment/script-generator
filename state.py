"""session_stateのラッパー

注意: text_areaのkeyは、描画されない回に session_state から消える。
そのため本文は st.session_state["texts"] にも保存しておく。
"""
import streamlit as st

from steps import STEP_BY_KEY, STEPS, index_of


def init():
    ss = st.session_state
    ss.setdefault("texts", {})      # {(slide, step_key): 本文}
    ss.setdefault("proposals", {})  # {(slide, step_key): (修正案, 修正指示)}
    ss.setdefault("steps", {})      # {slide: 現在のstep_key}
    ss.setdefault("signature", None)
    ss.setdefault("selected", 0)


def reset(signature):
    ss = st.session_state
    ss["texts"] = {}
    ss["proposals"] = {}
    ss["steps"] = {}
    ss["selected"] = 0
    ss["signature"] = signature
    ss.pop("job", None)
    for k in list(ss.keys()):
        if k.startswith(("editor_", "revise_")):
            del ss[k]


# ---------- キー ----------
def editor_key(slide: int, step_key: str) -> str:
    return f"editor_{slide}_{step_key}"


def revise_key(slide: int, step_key: str) -> str:
    return f"revise_{slide}_{step_key}"


# ---------- 本文 ----------
def get_text(slide: int, step_key: str) -> str:
    k = editor_key(slide, step_key)
    if k in st.session_state:  # 編集中の最新値を優先
        return st.session_state[k]
    return st.session_state["texts"].get((slide, step_key), "")


def save_text(slide: int, step_key: str, text: str):
    st.session_state["texts"][(slide, step_key)] = text


def set_text(slide: int, step_key: str, text: str):
    """保存 + エディタにも反映（エディタ描画前に呼ぶこと）"""
    save_text(slide, step_key, text)
    st.session_state[editor_key(slide, step_key)] = text


def sync_from_editor(slide: int, step_key: str):
    """text_area の on_change 用"""
    save_text(slide, step_key, st.session_state[editor_key(slide, step_key)])


# ---------- 修正案 ----------
def get_proposal(slide: int, step_key: str):
    return st.session_state["proposals"].get((slide, step_key))


def set_proposal(slide: int, step_key: str, text: str, instruction: str):
    st.session_state["proposals"][(slide, step_key)] = (text, instruction)


def clear_proposal(slide: int, step_key: str):
    st.session_state["proposals"].pop((slide, step_key), None)


def apply_proposal(slide: int, step_key: str):
    """on_click用：修正案を台本に反映"""
    proposal = get_proposal(slide, step_key)
    if proposal:
        set_text(slide, step_key, proposal[0])
    clear_proposal(slide, step_key)


def discard_proposal(slide: int, step_key: str):
    """on_click用：修正案を破棄"""
    clear_proposal(slide, step_key)


# ---------- ステップ ----------
def get_step(slide: int) -> str:
    return st.session_state["steps"].get(slide, STEPS[0].key)


def set_step(slide: int, step_key: str):
    st.session_state["steps"][slide] = step_key


def go_next(slide: int):
    """on_click用：次のステップへ。台本が空なら自動で生成を予約"""
    i = index_of(get_step(slide))
    if i + 1 >= len(STEPS):
        return
    nxt = STEPS[i + 1]
    set_step(slide, nxt.key)
    if not get_text(slide, nxt.key):
        queue_job({"type": "generate", "slide": slide, "step": nxt.key})


def go_prev(slide: int):
    i = index_of(get_step(slide))
    if i > 0:
        set_step(slide, STEPS[i - 1].key)


# ---------- スライド一覧用 ----------
def select(slide: int):
    st.session_state["selected"] = slide


def status(slide: int) -> str:
    if slide == st.session_state["selected"]:
        step = STEP_BY_KEY[get_step(slide)]
        return f"編集中｜ステップ{step.mark}"
    done = sum(1 for s in STEPS if get_text(slide, s.key))
    if done == len(STEPS):
        return "作成済み"
    if done:
        return f"途中（{done}/{len(STEPS)}）"
    return "未作成"


# ---------- ジョブ ----------
def queue_job(job: dict):
    """on_clickから呼ぶ。実処理は app.py の run_job で行う"""
    st.session_state["job"] = job