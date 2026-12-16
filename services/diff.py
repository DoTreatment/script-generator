"""元の台本と修正案の差分（Streamlit非依存）

段落 → 文 の順で比べる。変わった文だけ changed=True にする。
"""
import difflib
import re
from dataclasses import dataclass

_SENT = re.compile(r"[^。！？!?\n]*[。！？!?]+|[^。！？!?\n]+")


@dataclass
class Row:
    left: list   # [(文, 変更ありか)]
    right: list
    changed: bool


def _paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]


def _sentences(paragraph: str) -> list[str]:
    return [m.group(0) for m in _SENT.finditer(paragraph) if m.group(0).strip()]


def _sentence_diff(sa: list[str], sb: list[str]):
    left, right = [], []
    sm = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        changed = tag != "equal"
        left += [(s, changed) for s in sa[i1:i2]]
        right += [(s, changed) for s in sb[j1:j2]]
    return left, right


def diff_rows(old: str, new: str) -> list[Row]:
    a, b = _paragraphs(old), _paragraphs(new)
    rows = []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for p in a[i1:i2]:
                rows.append(Row([(p, False)], [(p, False)], False))
        else:
            sa = [s for p in a[i1:i2] for s in _sentences(p)]
            sb = [s for p in b[j1:j2] for s in _sentences(p)]
            left, right = _sentence_diff(sa, sb)
            rows.append(Row(left, right, True))
    return rows


def count_changes(rows: list[Row]) -> int:
    return sum(1 for r in rows if r.changed)
