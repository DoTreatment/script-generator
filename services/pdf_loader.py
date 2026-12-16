"""PDF -> スライド（Streamlit非依存）"""
import base64
from dataclasses import dataclass
from io import BytesIO

import fitz  # PyMuPDF
from PIL import Image

THUMB_WIDTH = 240
MID_WIDTH = 640


@dataclass
class Slide:
    full: Image.Image  # LLMに渡す元画像
    thumb_url: str     # 一覧用（data URL）
    mid_url: str       # 選択中カード用（data URL）


def _data_url(img: Image.Image, width: int) -> str:
    ratio = width / img.width
    small = img.resize((width, int(img.height * ratio)))
    buf = BytesIO()
    small.save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{b64}"


def pdf_to_slides(pdf_bytes: bytes) -> list[Slide]:
    slides = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
        for page in pdf:
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            full = Image.open(BytesIO(pix.tobytes("png"))).convert("RGB")
            slides.append(
                Slide(
                    full=full,
                    thumb_url=_data_url(full, THUMB_WIDTH),
                    mid_url=_data_url(full, MID_WIDTH),
                )
            )
    return slides
