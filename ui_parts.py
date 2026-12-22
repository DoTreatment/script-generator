"""UI部品（状態の読み書きとジョブの予約だけ。API呼び出しはしない）"""
import html
import json
import math
import re

import streamlit as st
import streamlit.components.v1 as stc

import state
from services.dialogue import parse_dialogue
from services.diff import count_changes, diff_rows
from services.export import build_text, filename, to_bytes
from services.generators import count_pairs
from steps import STEP_BY_KEY, STEPS, index_of
from styles import CSS

EDITOR_HEIGHT = 620  # 台本エディタ・チャット・カード一覧の高さ


def inject_css():
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


def header():
    st.markdown(
        '<div class="eyebrow">対話形式教材作成支援</div>'
        '<div class="app-title">講義台本作成システム</div>'
        '<div class="rule"><span></span></div>',
        unsafe_allow_html=True,
    )


# ---------------- コピーボタン ----------------
def _embed(doc: str, height: int):
    """小さなHTML部品を埋め込む（新しいStreamlitは st.iframe、古いものは components.v1.html）"""
    if hasattr(st, "iframe"):
        st.iframe(doc, height=height)
    else:
        stc.html(doc, height=height)


def copy_button(text: str, label: str = "コピー"):
    """押すと、textをクリップボードにコピーする（ブラウザ側で動くので、画面は再描画されない）"""
    payload = json.dumps(text).replace("<", "\\u003c")  # "<" を無害化（台本はJS文字列として埋め込む）
    disabled = "" if text.strip() else "disabled"
    doc = (
        f"""
<style>
  body {{ margin: 0; }}
  button {{ width: 100%; height: 40px; box-sizing: border-box; border: 1px solid #c4c7ce;
           border-radius: 8px; background: #fff; color: #3a3c44; cursor: pointer;
           font: 700 14px 'Noto Sans JP', 'Hiragino Sans', 'Yu Gothic', sans-serif; }}
  button:hover:not(:disabled) {{ border-color: #d0145a; color: #d0145a; }}
  button:disabled {{ color: #9a9da6; background: #f7f7f8; cursor: not-allowed; }}
</style>
<button id="b" {disabled}>{label}</button>
<script>
  const text = {payload};
  const b = document.getElementById('b');
  function legacy() {{
    const t = document.createElement('textarea');
    t.value = text; t.style.position = 'fixed'; t.style.opacity = '0';
    document.body.appendChild(t); t.select();
    let ok = false;
    try {{ ok = document.execCommand('copy'); }} catch (e) {{}}
    document.body.removeChild(t);
    return ok;
  }}
  b.addEventListener('click', async () => {{
    let ok = false;
    try {{ await navigator.clipboard.writeText(text); ok = true; }} catch (e) {{ ok = legacy(); }}
    b.textContent = ok ? 'コピーしました' : 'コピーできませんでした';
    setTimeout(() => {{ b.textContent = '{label}'; }}, 1600);
  }});
</script>
"""
    )
    _embed(doc, 42)


# ---------------- 左：スライド一覧 ----------------
def _slide_card(slides, i: int):
    selected = st.session_state["selected"]
    s = slides[i]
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


def group_settings(n: int):
    """つながったスライド（同じトピックを数枚で説明）の範囲を指定する"""
    ss = st.session_state
    groups = state.get_groups()
    with st.expander("つながったスライドの設定", expanded=bool(groups)):
        st.caption("1つのトピックを数枚で説明しているときに、その範囲を指定します。")
        for gi in range(len(groups)):
            ss.setdefault(f"grp_s_{gi}", groups[gi][0] + 1)
            ss.setdefault(f"grp_e_{gi}", groups[gi][1] + 1)
            c0, c1, c2, c3 = st.columns([2.2, 1.6, 1.6, 1], vertical_alignment="center")
            c0.markdown(f"**{state.group_name(gi)}**")
            for col, key in ((c1, f"grp_s_{gi}"), (c2, f"grp_e_{gi}")):
                col.number_input(
                    "枚目",
                    min_value=1,
                    max_value=n,
                    step=1,
                    key=key,
                    label_visibility="collapsed",
                    on_change=state.sync_group,
                    args=(gi,),
                )
            c3.button(
                "×",
                key=f"grp_del_{gi}",
                help="この範囲を削除",
                on_click=state.remove_group,
                args=(gi,),
            )
        if groups:
            st.caption("左が開始、右が終了のスライド番号です。")
        if state.groups_overlap():
            st.warning("範囲が重なっています。")
        st.button(
            "＋ 範囲を追加",
            key="grp_add",
            use_container_width=True,
            on_click=state.add_group,
        )


def slide_list(slides):
    st.markdown('<div class="side-label">スライド一覧</div>', unsafe_allow_html=True)
    group_settings(len(slides))
    i = 0
    while i < len(slides):
        gi = state.group_index(i)
        if gi is None:
            _slide_card(slides, i)
            i += 1
            continue
        s, e = state.get_groups()[gi]
        e = min(e, len(slides) - 1)
        try:
            box = st.container(border=True, key=f"grp_box_{gi}_{i}")
        except TypeError:  # 古いStreamlit：keyなし
            box = st.container(border=True)
        with box:
            st.markdown(
                f'<div class="grp-label">{state.group_name(gi)}'
                f"<span>{s + 1}〜{e + 1}枚目</span></div>",
                unsafe_allow_html=True,
            )
            for j in range(i, e + 1):
                _slide_card(slides, j)
        i = e + 1


def _nums(idx: list) -> str:
    return "・".join(str(i + 1) for i in idx) + "枚目"


def group_banner(slide: int):
    """①：同じまとまりの中で、何を参考にして作るかを1行で見せる"""
    gi = state.group_index(slide)
    if gi is None:
        return
    s, e = state.get_groups()[gi]
    prev_idx, next_idx = state.context_slides(slide)
    parts = []
    if prev_idx:
        parts.append(f"前の台本（{_nums(prev_idx)}）")
    if next_idx:
        parts.append(f"後ろの画像（{_nums(next_idx)}）")
    detail = "と、".join(parts) + "を参考にして作ります" if parts else ""
    title = f"{state.group_name(gi)}（{s + 1}〜{e + 1}枚目）の{slide - s + 1}枚目"
    st.markdown(
        f'<div class="group-banner"><span class="n">{html.escape(title)}</span>'
        f'<span class="d">{html.escape(detail)}</span></div>',
        unsafe_allow_html=True,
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


def _view_toggle(slide: int) -> str:
    """台本 / チャット の切り替え。選ばれた表示名を返す"""
    options = ["チャット", "台本"]
    key = f"view_{slide}"
    if hasattr(st, "segmented_control"):
        v = st.segmented_control(
            "表示", options, default="チャット", key=key, label_visibility="collapsed"
        )
    else:  # 古いStreamlit用
        v = st.radio("表示", options, horizontal=True, key=key, label_visibility="collapsed")
    return v or "チャット"


def step_header(slide: int, step_key: str, show_generate: bool = True) -> str:
    """見出し + (③なら)表示切り替え + コピー + 元に戻す/生成ボタン。表示モードを返す"""
    step = STEP_BY_KEY[step_key]
    mode = "台本"
    mid = cpy = None

    if show_generate and step.chat_view:
        left, mid, cpy, right = st.columns([3, 1.8, 1.1, 1.4], vertical_alignment="center")
        with mid:
            mode = _view_toggle(slide)
    elif show_generate:
        left, cpy, right = st.columns([4, 1.1, 1.4], vertical_alignment="center")
    else:
        left, right = st.columns([4, 1.4])

    with left:
        st.markdown(
            f'<div class="step-title">スライド{slide + 1}｜{step.label}</div>',
            unsafe_allow_html=True,
        )
    if not show_generate:
        return mode

    if step.kind == "pairs":
        has_content = bool(state.get_supplements(slide))
    else:
        has_content = bool(state.get_text(slide, step_key))

    if has_content:
        with cpy:
            copy_button(state.get_text(slide, step_key))
        with right:
            st.button(
                "元に戻す",
                key=f"undo_{slide}_{step_key}",
                use_container_width=True,
                disabled=not state.has_history(slide, step_key),
                help="AIが書き換える前の状態に戻します",
                on_click=state.undo,
                args=(slide, step_key),
            )
    else:
        with right:
            st.button(
                step.button,
                key=f"gen_{slide}_{step_key}",
                type="primary",
                use_container_width=True,
                on_click=state.queue_job,
                args=({"type": "generate", "slide": slide, "step": step_key},),
            )
    return mode


# ---------------- 案内・条件の入力 ----------------
def guide(slide: int, step_key: str, setup_phase: bool = False):
    """「このステップでやること」。閉じても、ボタンでまた開ける"""
    step = STEP_BY_KEY[step_key]
    text = step.guide if (setup_phase or not step.guide_edit) else step.guide_edit
    if not text:
        return

    if step_key in st.session_state["guide_closed"]:
        st.button(
            "このステップの案内を表示",
            key=f"guide_open_{step_key}",
            on_click=state.toggle_guide,
            args=(step_key,),
        )
        return

    body = html.escape(text)
    body = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", body)
    c1, c2 = st.columns([9, 1.6], vertical_alignment="top")
    with c1:
        st.markdown(
            f'<div class="guide"><span class="t">このステップでやること</span>'
            f'<div class="b">{body}</div></div>',
            unsafe_allow_html=True,
        )
    with c2:
        st.button(
            "案内を閉じる",
            key=f"guide_close_{step_key}",
            use_container_width=True,
            on_click=state.toggle_guide,
            args=(step_key,),
        )


def setup_form(slide: int, step_key: str):
    """①の最初：台本に反映してほしいこと・前提の入力（すべて任意）"""
    ss = st.session_state
    saved = state.get_conditions(slide)
    for f in state.COND_FIELDS:
        k = state.cond_key(f, slide)
        if k not in ss:  # 描画されない回にkeyが消えるので、保存した値から戻す
            ss[k] = saved.get(f, "")
    if "cond_shared_w" not in ss:
        ss["cond_shared_w"] = ss["use_shared_cond"]

    with st.container(border=True):
        st.markdown(
            '<div class="form-title">台本に反映してほしいこと・前提'
            "<span>すべて任意です。入力した内容は、②③にも引き継がれます</span></div>",
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2)
        with c1:
            st.text_input(
                "授業の対象",
                key=state.cond_key("target", slide),
                placeholder="例：情報系学部の1年生",
            )
        with c2:
            st.text_input(
                "前提知識",
                key=state.cond_key("prior", slide),
                placeholder="例：プログラミングは未経験",
            )
        st.text_area(
            "強調したいこと・追加の指示",
            key=state.cond_key("extra", slide),
            height=150,
            placeholder="例：定義は短く示してほしい。詳しい例は、あとで自分で足したい。",
        )
        st.checkbox(
            "ほかのスライドにも、同じ条件を使う",
            key="cond_shared_w",
            on_change=state.sync_shared,
        )

    _, b1, b2 = st.columns([4, 1.6, 2], vertical_alignment="center")
    with b1:
        st.button(
            "条件なしでつくる",
            key=f"start_plain_{slide}",
            use_container_width=True,
            on_click=state.start_script,
            args=(slide, step_key, False),
        )
    with b2:
        st.button(
            "この条件で台本をつくる",
            key=f"start_cond_{slide}",
            type="primary",
            use_container_width=True,
            on_click=state.start_script,
            args=(slide, step_key, True),
        )


# ---------------- 編集モード（文章：①③） ----------------
def chat_view(slide: int, step_key: str):
    """③の台本を、話者ごとの吹き出しで表示（確認用・読むだけ）"""
    text = state.get_text(slide, step_key)
    if not text.strip():
        st.info("対話形式の台本ができると、ここにチャットで表示されます。")
        return

    turns = parse_dialogue(text)
    if turns is None:
        st.warning("話者（教員：／学習者：）を読み取れなかったため、台本表示にしています。")
        script_editor(slide, step_key)
        return

    st.caption("チャット表示は確認用です。文面を直すときは「台本」に切り替えてください。")
    parts = []
    for t in turns:
        body = html.escape(t.text).replace("\n", "<br>")
        if t.role == "teacher":
            parts.append(f'<div class="msg t"><span class="who">教員</span><div class="bub">{body}</div></div>')
        elif t.role == "learner":
            parts.append(f'<div class="msg l"><span class="who">学習者</span><div class="bub">{body}</div></div>')
        elif t.role == "label":
            parts.append(f'<div class="sep">{body}</div>')
        else:
            parts.append(f'<div class="note">{body}</div>')

    with st.container(height=EDITOR_HEIGHT, border=True):
        st.markdown(f'<div class="chat">{"".join(parts)}</div>', unsafe_allow_html=True)


def script_editor(slide: int, step_key: str):
    key = state.editor_key(slide, step_key)
    if key not in st.session_state:
        st.session_state[key] = st.session_state["texts"].get((slide, step_key), "")

    st.text_area(
        "台本編集エリア",
        key=key,
        height=EDITOR_HEIGHT,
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
    """下部：前へ / 次のステップへ（最後のステップは、保存ボタン）"""
    st.divider()
    i = index_of(step_key)
    last = i + 1 >= len(STEPS)

    if last:
        left, mid, b_all, b_one = st.columns([2.2, 1.7, 2.3, 2], vertical_alignment="center")
    else:
        left, mid, right = st.columns([2, 3, 3], vertical_alignment="center")

    with left:
        if i > 0:
            st.button(
                f"←　{STEPS[i - 1].label}に戻る",
                key=f"prev_{slide}_{step_key}",
                on_click=state.go_prev,
                args=(slide,),
            )

    if last:
        with mid:
            st.caption("テキスト (.txt) で保存します")
        _save_buttons(slide, step_key, b_all, b_one)
        return

    with mid:
        if STEP_BY_KEY[step_key].kind == "pairs":
            adopted, total = count_pairs(state.get_supplements(slide))
            if total:
                st.caption(f"採用した{adopted}組で、次のステップをつくります。")

    with right:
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


def _save_buttons(slide: int, step_key: str, col_all, col_one):
    """最後のステップの台本を .txt で保存（このスライド / 全スライド）"""
    ss = st.session_state
    pdf_name = ss.get("pdf_name", "")
    n = ss.get("n_slides", 0)

    this_text = state.get_text(slide, step_key)
    all_scripts = [(i, state.get_text(i, step_key)) for i in range(n)]
    done = [(i, t) for i, t in all_scripts if t.strip()]

    with col_all:
        st.download_button(
            "全スライドをまとめて保存",
            data=to_bytes(build_text(done, with_headings=True)),
            file_name=filename(pdf_name),
            mime="text/plain",
            key=f"save_all_{step_key}",
            use_container_width=True,
            disabled=not done,
        )
    with col_one:
        st.download_button(
            "このスライドを保存",
            data=to_bytes(build_text([(slide, this_text)], with_headings=False)),
            file_name=filename(pdf_name, slide),
            mime="text/plain",
            key=f"save_one_{slide}_{step_key}",
            type="primary",
            use_container_width=True,
            disabled=not this_text.strip(),
        )


# ---------------- 比較モード（文章：①③） ----------------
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


# ---------------- ②：質問と補足（コンパクトな行） ----------------
PAIR_COLS = [1, 3.2, 5.8]  # 採用 / 質問 / 補足


def _pair_height(pair: dict) -> int:
    """文字数から、テキスト欄の高さを見積もる（長い補足でもスクロールしにくくする）"""
    la = math.ceil(len(pair["answer"]) / 30)
    lq = math.ceil(len(pair["question"]) / 17)
    return max(68, int(max(la, lq) * 22.4 + 26))


def pairs_view(slide: int):
    topics = state.get_supplements(slide)
    if not topics:
        st.info("「補足文・質問文をつくる」を押すと、質問と補足の組がここに並びます。")
        return

    adopted, total = count_pairs(topics)
    c1, c_p, c2, c3 = st.columns([5, 1.3, 1.3, 1.3], vertical_alignment="center")
    with c1:
        st.markdown(
            f'<div class="sum"><b>採用 {adopted} / {total}組</b>'
            "<span>チェックした組だけが、次のステップに使われます。文面は直接編集できます。</span></div>",
            unsafe_allow_html=True,
        )
    with c_p:
        st.button(
            "前提を直す",
            key=f"premise_btn_{slide}",
            type="primary" if state.is_premise_open(slide) else "secondary",
            use_container_width=True,
            on_click=state.toggle_premise,
            args=(slide,),
        )
    with c2:
        st.button(
            "すべて選ぶ",
            key=f"all_on_{slide}",
            use_container_width=True,
            on_click=state.set_all_adopted,
            args=(slide, True),
        )
    with c3:
        st.button(
            "すべて外す",
            key=f"all_off_{slide}",
            use_container_width=True,
            on_click=state.set_all_adopted,
            args=(slide, False),
        )

    if state.is_premise_open(slide):
        _premise_panel(slide)

    h1, h2, h3 = st.columns(PAIR_COLS)
    h1.markdown('<div class="colhead">採用</div>', unsafe_allow_html=True)
    h2.markdown('<div class="colhead">学習者の質問</div>', unsafe_allow_html=True)
    h3.markdown('<div class="colhead t">教員の補足</div>', unsafe_allow_html=True)

    with st.container(height=EDITOR_HEIGHT - 50, border=False):
        for ti, topic in enumerate(topics):
            _topic_header(slide, ti, topic)
            for pair in topic["pairs"]:
                _pair_row(slide, pair)
            if state.is_add_open(slide, ti):
                _add_panel(slide, ti)


def _premise_panel(slide: int):
    """スライドの前提が違っていたとき、正しい前提を入れて、②全体を書き換える"""
    ss = st.session_state
    if state.premise_carry_key(slide) not in ss:
        ss[state.premise_carry_key(slide)] = True

    with st.container(border=True):
        st.markdown(
            '<div class="form-title">前提を直して、全体を書き換える'
            "<span>採用のチェックと並び順は、そのまま残ります</span></div>",
            unsafe_allow_html=True,
        )
        st.caption(
            "このスライドの前提が違っていたら、正しい前提を書いてください。"
            "すべての質問と補足を、その前提で書き換えます。"
            "（①の台本も同じ前提で直しておくと、食い違いがなくなります）"
        )
        st.text_area(
            "正しい前提",
            key=state.premise_key(slide),
            height=90,
            label_visibility="collapsed",
            placeholder="例：「テーブル」は食事をする机ではなく、データベースでデータを管理する表を指しています。",
        )
        c1, c2, c3, c4 = st.columns([4, 3, 1, 2.4], vertical_alignment="center")
        with c1:
            st.checkbox("③にも、この前提を引き継ぐ", key=state.premise_carry_key(slide))
        with c2:
            st.caption("書き換えたあとも、「元に戻す」で戻せます")
        with c3:
            st.button(
                "閉じる",
                key=f"premise_close_{slide}",
                use_container_width=True,
                on_click=state.toggle_premise,
                args=(slide,),
            )
        with c4:
            st.button(
                "この前提で全部書き換える",
                key=f"premise_go_{slide}",
                type="primary",
                use_container_width=True,
                on_click=state.start_rewrite,
                args=(slide,),
            )


def _topic_header(slide: int, ti: int, topic: dict):
    c_title, c_btn = st.columns([6, 1.3], vertical_alignment="center")
    with c_title:
        st.markdown(
            f'<div class="topic-h">＜{html.escape(topic["topic"])}＞'
            f'<span>{len(topic["pairs"])}組</span></div>',
            unsafe_allow_html=True,
        )
    with c_btn:
        st.button(
            "＋ 追加",
            key=f"add_{slide}_{ti}",
            type="primary" if state.is_add_open(slide, ti) else "secondary",
            use_container_width=True,
            on_click=state.toggle_add,
            args=(slide, ti),
        )


def _add_panel(slide: int, ti: int):
    """先生の意見を入れて、質問と補足を1組追加する"""
    with st.container(border=True):
        c1, c2, c3 = st.columns([6, 1.8, 1], vertical_alignment="bottom")
        with c1:
            st.text_input(
                "追加したい内容や、先生の意見（空欄ならおまかせ）",
                key=state.hint_key(slide, ti),
                placeholder="例：沸点が気圧で変わることも、質問に入れたい",
            )
        with c2:
            st.button(
                "質問と補足を生成",
                key=f"addgo_{slide}_{ti}",
                type="primary",
                use_container_width=True,
                on_click=state.queue_job,
                args=({"type": "add_pair", "slide": slide, "step": state.SUPP, "topic": ti},),
            )
        with c3:
            st.button(
                "閉じる",
                key=f"addclose_{slide}_{ti}",
                use_container_width=True,
                on_click=state.toggle_add,
                args=(slide, ti),
            )


def _pair_row(slide: int, pair: dict):
    pid = pair["id"]
    ak = state.pair_key("adopt", slide, pid)
    qk = state.pair_key("q", slide, pid)
    ck = state.pair_key("a", slide, pid)
    for k, v in ((ak, pair["adopted"]), (qk, pair["question"]), (ck, pair["answer"])):
        if k not in st.session_state:  # 描画されない回にkeyが消えるので、データから戻す
            st.session_state[k] = v

    height = _pair_height(pair)
    disabled = not pair["adopted"]

    with st.container(border=True):
        c_ad, c_q, c_a = st.columns(PAIR_COLS, vertical_alignment="center")
        with c_ad:
            st.checkbox(
                "採用" if pair["adopted"] else "不採用",
                key=ak,
                on_change=state.sync_adopt,
                args=(slide, pid, ak),
            )
        with c_q:
            st.text_area(
                "学習者の質問",
                key=qk,
                height=height,
                disabled=disabled,
                label_visibility="collapsed",
                on_change=state.sync_field,
                args=(slide, pid, "question", qk),
            )
        with c_a:
            st.text_area(
                "教員の補足",
                key=ck,
                height=height,
                disabled=disabled,
                label_visibility="collapsed",
                on_change=state.sync_field,
                args=(slide, pid, "answer", ck),
            )
