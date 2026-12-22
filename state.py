"""session_stateのラッパー

注意: ウィジェットのkeyは、描画されない回に session_state から消える。
そのため本文は st.session_state["texts"]、②の組は ["supplements"] にも保存しておく。
"""
import copy

import streamlit as st

from services.generators import format_supplements
from steps import STEP_BY_KEY, STEPS, index_of

SUPP = "supplement1"  # ②（質問と補足の組）のstep key
HISTORY_MAX = 20      # 「元に戻す」で戻れる回数


def init():
    ss = st.session_state
    ss.setdefault("texts", {})        # {(slide, step_key): 本文}
    ss.setdefault("proposals", {})    # {(slide, step_key): (修正案, 修正指示)}
    ss.setdefault("supplements", {})  # {slide: [topic, ...]}  ②のデータ
    ss.setdefault("add_open", {})     # {(slide, topic_index): 追加パネルが開いているか}
    ss.setdefault("history", {})      # {(slide, step_key): [AIが書き換える前の状態, ...]}
    ss.setdefault("conditions", {})   # {"_shared" or slide: {"target","prior","extra"}}
    ss.setdefault("use_shared_cond", True)  # 条件を全スライド共通にするか
    ss.setdefault("guide_closed", set())  # 案内を閉じたstep key
    ss.setdefault("premises", {})        # {slide: [訂正した前提, ...]}
    ss.setdefault("premise_open", set())  # 「前提を直す」パネルを開いているスライド
    ss.setdefault("groups", [])       # [[開始, 終了], ...] つながったスライド（0始まり・両端を含む）
    ss.setdefault("ctx_snap", {})     # {slide: ①を作ったときの「前の台本」}
    ss.setdefault("steps", {})        # {slide: 現在のstep_key}
    ss.setdefault("signature", None)
    ss.setdefault("selected", 0)


def reset(signature):
    ss = st.session_state
    ss["texts"] = {}
    ss["proposals"] = {}
    ss["supplements"] = {}
    ss["add_open"] = {}
    ss["history"] = {}
    ss["premises"] = {}
    ss["premise_open"] = set()
    ss["conditions"] = {}
    ss["use_shared_cond"] = True
    ss["groups"] = []
    ss["ctx_snap"] = {}
    ss["steps"] = {}
    ss["selected"] = 0
    ss["signature"] = signature
    ss.pop("job", None)
    for k in list(ss.keys()):
        if k.startswith(("editor_", "revise_", "pair_", "cond_", "grp_")):
            del ss[k]


# ---------- キー ----------
def editor_key(slide: int, step_key: str) -> str:
    return f"editor_{slide}_{step_key}"


def revise_key(slide: int, step_key: str) -> str:
    return f"revise_{slide}_{step_key}"


def pair_key(kind: str, slide: int, pid: str) -> str:
    return f"pair_{kind}_{slide}_{pid}"  # kind: adopt / q / a


# ---------- 本文 ----------
def get_text(slide: int, step_key: str) -> str:
    """②は、採用された組を文章にしたもの（採用が0なら空）を返す"""
    if step_key == SUPP:
        return format_supplements(get_supplements(slide))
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


# ---------- 修正案（①③用） ----------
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
        push_history(slide, step_key)
        set_text(slide, step_key, proposal[0])
    clear_proposal(slide, step_key)


def discard_proposal(slide: int, step_key: str):
    """on_click用：修正案を破棄"""
    clear_proposal(slide, step_key)


# ---------- ②：質問と補足の組 ----------
def get_supplements(slide: int) -> list:
    return st.session_state["supplements"].get(slide, [])


def set_supplements(slide: int, topics: list):
    st.session_state["supplements"][slide] = topics


def _find_pair(slide: int, pid: str):
    for t in get_supplements(slide):
        for p in t["pairs"]:
            if p["id"] == pid:
                return p
    return None


def sync_field(slide: int, pid: str, field: str, widget_key: str):
    """text_area の on_change 用（field: question / answer）"""
    p = _find_pair(slide, pid)
    if p is not None:
        p[field] = st.session_state[widget_key]


def sync_adopt(slide: int, pid: str, widget_key: str):
    """checkbox の on_change 用"""
    p = _find_pair(slide, pid)
    if p is not None:
        p["adopted"] = bool(st.session_state[widget_key])


def set_all_adopted(slide: int, value: bool):
    """on_click用：すべて選ぶ / すべて外す"""
    for t in get_supplements(slide):
        for p in t["pairs"]:
            p["adopted"] = value
            st.session_state[pair_key("adopt", slide, p["id"])] = value


def _clear_pair_widget_keys(slide: int):
    """画面部品のkeyが古い値を持ったままなので消す（次の描画でデータから戻る）"""
    ss = st.session_state
    for prefix in ("pair_adopt_", "pair_q_", "pair_a_"):
        for k in [k for k in ss if k.startswith(f"{prefix}{slide}_")]:
            del ss[k]


def replace_supplements(slide: int, topics: list):
    """②の全体を差し替える（画面部品のkeyも更新される）"""
    _clear_pair_widget_keys(slide)
    set_supplements(slide, topics)


def sync_pairs_from_widgets(slide: int):
    """画面で編集中の最新の文面・チェックを、データに取り込む（AIに渡す直前に呼ぶ）"""
    ss = st.session_state
    for t in get_supplements(slide):
        for p in t["pairs"]:
            for kind, field in (("q", "question"), ("a", "answer")):
                k = pair_key(kind, slide, p["id"])
                if k in ss:
                    p[field] = ss[k]
            ak = pair_key("adopt", slide, p["id"])
            if ak in ss:
                p["adopted"] = bool(ss[ak])


# ---------- 前提の訂正（②全体を書き換える） ----------
def get_premises(slide: int) -> list:
    return list(st.session_state["premises"].get(slide, []))


def add_premise(slide: int, text: str):
    st.session_state["premises"].setdefault(slide, []).append(text)


def is_premise_open(slide: int) -> bool:
    return slide in st.session_state["premise_open"]


def toggle_premise(slide: int):
    """on_click用：「前提を直す」パネルを開閉"""
    opened = st.session_state["premise_open"]
    if slide in opened:
        opened.discard(slide)
    else:
        opened.add(slide)


def close_premise(slide: int):
    st.session_state["premise_open"].discard(slide)
    st.session_state[premise_key(slide)] = ""


def premise_key(slide: int) -> str:
    return f"pair_premise_{slide}"


def premise_carry_key(slide: int) -> str:
    return f"pair_premise_carry_{slide}"


def start_rewrite(slide: int):
    """on_click用：入力された前提を読み取って、書き換えを予約する"""
    ss = st.session_state
    queue_job(
        {
            "type": "rewrite_pairs",
            "slide": slide,
            "step": SUPP,
            "premise": ss.get(premise_key(slide), "").strip(),
            "carry": bool(ss.get(premise_carry_key(slide), True)),
        }
    )


def hint_key(slide: int, topic_index: int) -> str:
    return f"pair_hint_{slide}_{topic_index}"


def is_add_open(slide: int, topic_index: int) -> bool:
    return st.session_state["add_open"].get((slide, topic_index), False)


def toggle_add(slide: int, topic_index: int):
    """on_click用：トピックの「＋ 追加」パネルを開閉"""
    k = (slide, topic_index)
    st.session_state["add_open"][k] = not st.session_state["add_open"].get(k, False)


def close_add(slide: int, topic_index: int):
    st.session_state["add_open"][(slide, topic_index)] = False
    st.session_state[hint_key(slide, topic_index)] = ""


def append_pair(slide: int, topic_index: int, pair: dict):
    """トピックの末尾に組を追加"""
    topics = get_supplements(slide)
    if 0 <= topic_index < len(topics):
        topics[topic_index]["pairs"].append(pair)


# ---------- 元に戻す（AIが書き換えた操作だけ） ----------
def push_history(slide: int, step_key: str):
    """AIが内容を書き換える直前に呼ぶ。今の状態を保存する"""
    if step_key == SUPP:
        snap = {
            "topics": copy.deepcopy(get_supplements(slide)),
            "premises": get_premises(slide),
        }
    else:
        snap = get_text(slide, step_key)
    h = st.session_state["history"].setdefault((slide, step_key), [])
    h.append(snap)
    del h[:-HISTORY_MAX]


def has_history(slide: int, step_key: str) -> bool:
    return bool(st.session_state["history"].get((slide, step_key)))


def undo(slide: int, step_key: str):
    """on_click用：1つ前の状態に戻す"""
    h = st.session_state["history"].get((slide, step_key))
    if not h:
        return
    snap = h.pop()
    ss = st.session_state
    if step_key == SUPP:
        ss["premises"][slide] = list(snap["premises"])
        replace_supplements(slide, snap["topics"])
    else:
        set_text(slide, step_key, snap)
        clear_proposal(slide, step_key)


# ---------- 先生からの条件（①の最初に入力） ----------
COND_FIELDS = ("target", "prior", "extra")


def cond_key(field: str, slide: int) -> str:
    return f"cond_{field}_{slide}"


def _cond_scope(slide: int):
    return "_shared" if st.session_state.get("use_shared_cond", True) else slide


def get_conditions(slide: int) -> dict:
    """①で入力した条件 + このスライドで訂正した前提（premise）"""
    conds = dict(st.session_state["conditions"].get(_cond_scope(slide), {}))
    premises = get_premises(slide)
    if premises:
        conds["premise"] = "\n".join(premises)
    return conds


def sync_shared():
    """checkbox の on_change 用"""
    st.session_state["use_shared_cond"] = bool(st.session_state["cond_shared_w"])


def start_script(slide: int, step_key: str, use_conditions: bool):
    """on_click用：入力された条件を保存して、生成を予約する"""
    ss = st.session_state
    conds = {}
    if use_conditions:
        for f in COND_FIELDS:
            v = ss.get(cond_key(f, slide), "").strip()
            if v:
                conds[f] = v
    ss["conditions"][_cond_scope(slide)] = conds
    queue_job({"type": "generate", "slide": slide, "step": step_key})


# ---------- つながったスライド（まとまり） ----------
def get_groups() -> list:
    return st.session_state["groups"]


def group_index(slide: int):
    """このスライドが入っているまとまりの番号（なければ None）"""
    for gi, (s, e) in enumerate(get_groups()):
        if s <= slide <= e:
            return gi
    return None


def group_name(gi: int) -> str:
    return "まとまり" + chr(ord("A") + gi % 26)


def context_slides(slide: int):
    """(同じまとまりの前のスライド, 後ろのスライド) の番号リスト"""
    gi = group_index(slide)
    if gi is None:
        return [], []
    s, e = get_groups()[gi]
    return list(range(s, slide)), list(range(slide + 1, e + 1))


def _prev_fingerprint(slide: int) -> str:
    prev, _ = context_slides(slide)
    return "\x00".join(get_text(i, "script1") for i in prev)


def remember_context(slide: int):
    """①を作ったときの「前の台本」を覚えておく（あとで変わったか調べる）"""
    st.session_state["ctx_snap"][slide] = _prev_fingerprint(slide)


def is_stale(slide: int) -> bool:
    snap = st.session_state["ctx_snap"].get(slide)
    return (
        snap is not None
        and bool(get_text(slide, "script1"))
        and snap != _prev_fingerprint(slide)
    )


def groups_overlap() -> bool:
    gs = sorted(get_groups())
    return any(gs[i][1] >= gs[i + 1][0] for i in range(len(gs) - 1))


def _init_group_keys():
    ss = st.session_state
    for k in [k for k in ss if k.startswith("grp_s_") or k.startswith("grp_e_")]:
        del ss[k]
    for i, (s, e) in enumerate(get_groups()):
        ss[f"grp_s_{i}"] = s + 1
        ss[f"grp_e_{i}"] = e + 1


def add_group():
    n = st.session_state.get("n_slides", 1)
    groups = get_groups()
    start = min(groups[-1][1] + 1 if groups else 0, n - 1)
    groups.append([start, min(start + 1, n - 1)])
    _init_group_keys()


def remove_group(gi: int):
    groups = get_groups()
    if 0 <= gi < len(groups):
        del groups[gi]
    _init_group_keys()


def sync_group(gi: int):
    """範囲の入力が変わったとき（on_change用）"""
    ss = st.session_state
    s = int(ss[f"grp_s_{gi}"]) - 1
    e = int(ss[f"grp_e_{gi}"]) - 1
    if e < s:
        e = s
    get_groups()[gi] = [s, e]
    ss[f"grp_e_{gi}"] = e + 1


# ---------- 案内（このステップでやること） ----------
def toggle_guide(step_key: str):
    closed = st.session_state["guide_closed"]
    if step_key in closed:
        closed.discard(step_key)
    else:
        closed.add(step_key)


# ---------- ステップ ----------
def get_step(slide: int) -> str:
    return st.session_state["steps"].get(slide, STEPS[0].key)


def set_step(slide: int, step_key: str):
    st.session_state["steps"][slide] = step_key


def go_next(slide: int):
    """on_click用：次のステップへ。中身が空なら自動で生成を予約"""
    i = index_of(get_step(slide))
    if i + 1 >= len(STEPS):
        return
    nxt = STEPS[i + 1]
    set_step(slide, nxt.key)
    empty = (
        not get_supplements(slide) if nxt.key == SUPP else not get_text(slide, nxt.key)
    )
    if empty:
        queue_job({"type": "generate", "slide": slide, "step": nxt.key})


def go_prev(slide: int):
    i = index_of(get_step(slide))
    if i > 0:
        set_step(slide, STEPS[i - 1].key)


# ---------- スライド一覧用 ----------
def select(slide: int):
    st.session_state["selected"] = slide


def status(slide: int) -> str:
    stale = "｜前の台本が変わりました" if is_stale(slide) else ""
    if slide == st.session_state["selected"]:
        step = STEP_BY_KEY[get_step(slide)]
        return f"編集中｜ステップ{step.mark}{stale}"
    done = sum(1 for s in STEPS if get_text(slide, s.key))
    if done == len(STEPS):
        label = "作成済み"
    elif done:
        label = f"途中（{done}/{len(STEPS)}）"
    else:
        label = "未作成"
    return label + stale


# ---------- ジョブ ----------
def queue_job(job: dict):
    """on_clickから呼ぶ。実処理は app.py の run_job で行う"""
    st.session_state["job"] = job
