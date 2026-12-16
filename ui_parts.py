"""UI部品（状態の読み書きとジョブの予約だけ。API呼び出しはしない）"""
import html

import streamlit as st

import state as state
from services.diff import count_changes, diff_rows
from steps import STEP_BY_KEY, STEPS, index_of
from styles import CSS


def inject_css():
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


def header():
    st.markdown(
        '<div class="eyebrow">対話形式教材作成支援</div>'
        '<div class="app-title">講義台本作成システム</div>'
        '<div class="rule"><span></span></div>',
        unsafe_allow_html=True,
    )


# ---------------- 左：スライド一覧 ----------------
def slide_list(slides):
    st.markdown('<div class="side-label">スライド一覧</div>', unsafe_allow_html=True)
    selected = st.session_state["selected"]
    for i, s in enumerate(slides):
        cap = html.escape(state.status(i))
        if i == selected:
            st.markdown(
                f'<div class="card sel"><div class="thumb"><img src="{s.mid_url}">'
                f'<span class="badge">{i + 1}</span></div><div class="cap">{cap}</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="card small"><div class="thumb"><img src="{s.thumb_url}">'
                f'<span class="badge">{i + 1}</span></div><div class="cap">{cap}</div></div>',
                unsafe_allow_html=True,
            )
            st.button(
                "このスライドを編集",
                key=f"slide_btn_{i}",
                on_click=state.select,
                args=(i,),
                use_container_width=True,
            )


# ---------------- 右：ステップバー・見出し ----------------
def stepper(slide: int):
    cur = index_of(state.get_step(slide))
    cur_key = STEPS[cur].key
    reviewing = state.get_proposal(slide, cur_key) is not None

    parts = []
    for i, step in enumerate(STEPS):
        if i < cur:
            cls, circ, sub = "done", "✓", "完了"
        elif i == cur:
            cls, circ = "cur", str(i + 1)
            sub = "修正案を確認中" if reviewing else "編集中"
        else:
            cls, circ, sub = "todo", str(i + 1), "未着手"
        parts.append(
            f'<div class="step {cls}"><span class="circ">{circ}</span>'
            f'<span class="txt"><b>{step.name}</b><i>{sub}</i></span></div>'
        )
        if i < len(STEPS) - 1:
            parts.append(f'<span class="line {"on" if i < cur else ""}"></span>')

    st.markdown(f'<nav class="stepper">{"".join(parts)}</nav>', unsafe_allow_html=True)


def step_header(slide: int, step_key: str, show_generate: bool = True):
    step = STEP_BY_KEY[step_key]
    left, right = st.columns([4, 1.4])
    with left:
        st.markdown(
            f'<div class="step-title">スライド{slide + 1}｜{step.label}</div>',
            unsafe_allow_html=True,
        )
    if show_generate:
        has_text = bool(state.get_text(slide, step_key))
        with right:
            st.button(
                "つくり直す" if has_text else step.button,
                key=f"gen_{slide}_{step_key}",
                type="secondary" if has_text else "primary",
                use_container_width=True,
                on_click=state.queue_job,
                args=({"type": "generate", "slide": slide, "step": step_key},),
            )


# ---------------- 編集モード ----------------
def script_editor(slide: int, step_key: str):
    key = state.editor_key(slide, step_key)
    if key not in st.session_state:
        st.session_state[key] = st.session_state["texts"].get((slide, step_key), "")

    st.text_area(
        "台本編集エリア",
        key=key,
        height=420,
        on_change=state.sync_from_editor,
        args=(slide, step_key),
        placeholder="ここに生成された台本が表示されます。直接編集もできます。",
    )


def revision_box(slide: int, step_key: str):
    key = state.revise_key(slide, step_key)
    col_in, col_btn = st.columns([5, 1.4], vertical_alignment="bottom")
    with col_in:
        st.text_input("AIへの修正指示", key=key, placeholder="修正したい内容を入力...")
    with col_btn:
        st.button(
            "修正案をつくる",
            key=f"rev_{slide}_{step_key}",
            use_container_width=True,
            on_click=state.queue_job,
            args=({"type": "revise", "slide": slide, "step": step_key},),
        )


def edit_actions(slide: int, step_key: str):
    """下部：前へ / 次のステップへ"""
    st.divider()
    i = index_of(step_key)
    left, _, right = st.columns([2, 3, 3])

    with left:
        if i > 0:
            st.button(
                f"←　{STEPS[i - 1].label}に戻る",
                key=f"prev_{slide}_{step_key}",
                on_click=state.go_prev,
                args=(slide,),
            )

    with right:
        if i + 1 < len(STEPS):
            nxt = STEPS[i + 1]
            st.button(
                f"{nxt.label}へ進む　→",
                key=f"next_{slide}_{step_key}",
                type="primary",
                use_container_width=True,
                disabled=not state.get_text(slide, step_key),
                on_click=state.go_next,
                args=(slide,),
            )
        else:
            st.caption("最後のステップです。")


# ---------------- 比較モード ----------------
def _render_side(items) -> str:
    out = []
    for text, changed in items:
        t = html.escape(text)
        out.append(f'<span class="{{cls}}">{t}</span>' if changed else t)
    return "".join(out)


def compare_view(slide: int, step_key: str):
    proposal = state.get_proposal(slide, step_key)
    if not proposal:
        return
    new_text, instruction = proposal
    rows = diff_rows(state.get_text(slide, step_key), new_text)
    n = count_changes(rows)

    st.markdown(
        '<div class="banner"><div>'
        '<span class="lbl">AIへの修正指示</span>'
        f'<span class="ins">「{html.escape(instruction)}」</span></div>'
        '<div class="legend">'
        '<span><i class="sw-new"></i>変更・追加</span>'
        '<span><i class="sw-old"></i>変更前</span>'
        f'<span><b>変更 {n}か所</b></span></div></div>',
        unsafe_allow_html=True,
    )

    body = []
    for r in rows:
        chg = " chg" if r.changed else ""
        left = _render_side(r.left).replace("{cls}", "old")
        right = _render_side(r.right).replace("{cls}", "new")
        body.append(
            f'<div class="row"><div class="cell l{chg}">{left}</div>'
            f'<div class="cell r{chg}">{right}</div></div>'
        )
    st.markdown(
        '<div class="diff"><div class="head"><span>元の台本</span><span>修正案</span></div>'
        + "".join(body)
        + "</div>",
        unsafe_allow_html=True,
    )
    if n == 0:
        st.info("元の台本と変わっていません。")


def review_actions(slide: int, step_key: str):
    st.divider()
    left, _, right = st.columns([4, 1, 4])
    with left:
        st.markdown(
            '<div class="hint">反映するまで、元の台本は変わりません。</div>',
            unsafe_allow_html=True,
        )
    with right:
        c1, c2 = st.columns(2)
        with c1:
            st.button(
                "破棄する",
                key=f"discard_{slide}_{step_key}",
                use_container_width=True,
                on_click=state.discard_proposal,
                args=(slide, step_key),
            )
        with c2:
            st.button(
                "修正案を反映する",
                key=f"apply_{slide}_{step_key}",
                type="primary",
                use_container_width=True,
                on_click=state.apply_proposal,
                args=(slide, step_key),
            )
