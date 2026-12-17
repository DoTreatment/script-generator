"""③の台本テキストを、話者ごとの発言に分ける（Streamlit非依存）

prompt3 の出力形式を前提にする:
    教員：「〜」
    学習者：「〜」
    （発言と発言の間は1行空ける。複数スライドのときだけ【スライド1】のラベルが入る）
"""
import re
from dataclasses import dataclass

_SPEAKER = re.compile(r"^\s*(教員|先生|講師|学習者|学生|受講者)\s*[：:]\s*(.*)$")
_LABEL = re.compile(r"^\s*【.+】\s*$")
_ROLE = {
    "教員": "teacher", "先生": "teacher", "講師": "teacher",
    "学習者": "learner", "学生": "learner", "受講者": "learner",
}


@dataclass
class Turn:
    role: str  # teacher / learner / label / note
    text: str


def _strip_quotes(text: str) -> str:
    t = text.strip()
    if t.startswith("「"):
        t = t[1:]
    if t.endswith("」"):
        t = t[:-1]
    return t.strip()


def parse_dialogue(text: str):
    """発言のリストを返す。話者の行が1つも読めなければ None（呼び出し側で台本表示に戻す）"""
    turns: list[Turn] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        m = _SPEAKER.match(line)
        if m:
            turns.append(Turn(_ROLE[m.group(1)], m.group(2)))
        elif _LABEL.match(line):
            turns.append(Turn("label", line.strip()))
        elif turns and turns[-1].role in ("teacher", "learner", "note"):
            turns[-1].text += "\n" + line.strip()  # 発言が複数行のとき
        else:
            turns.append(Turn("note", line.strip()))

    if not any(t.role in ("teacher", "learner") for t in turns):
        return None

    for t in turns:
        if t.role in ("teacher", "learner"):
            t.text = _strip_quotes(t.text)
    return turns