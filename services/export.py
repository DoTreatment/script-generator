"""台本の書き出し（Streamlit非依存）"""
from datetime import date
from pathlib import Path


def build_text(scripts: list, with_headings: bool) -> str:
    """scripts: [(スライド番号(0始まり), 台本), ...]。空の台本は飛ばす。

    with_headings=True のとき、【スライド1】のような見出しを付けて並べる。
    """
    parts = []
    for idx, text in scripts:
        text = (text or "").strip()
        if not text:
            continue
        parts.append(f"【スライド{idx + 1}】\n{text}" if with_headings else text)
    return "\n\n".join(parts) + ("\n" if parts else "")


def to_bytes(text: str) -> bytes:
    """BOM付きUTF-8（Windowsのメモ帳などでも文字化けしにくい）"""
    return ("\ufeff" + text).encode("utf-8")


def filename(pdf_name: str, slide=None, today=None) -> str:
    """例: 講義資料_台本_2026-12-17.txt / 講義資料_台本_スライド2_2026-12-17.txt"""
    stem = Path(pdf_name or "講義資料").stem
    d = (today or date.today()).isoformat()
    mid = f"スライド{slide + 1}_" if slide is not None else ""
    return f"{stem}_台本_{mid}{d}.txt"
