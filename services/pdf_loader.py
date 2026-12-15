"""PDF -> 画像リスト（Streamlit非依存）"""
from io import BytesIO

import fitz  # PyMuPDF
from PIL import Image

THUMB_WIDTH = 240


def pdf_to_images(pdf_bytes: bytes) -> list[tuple[Image.Image, Image.Image]]:
    """各ページを (フル画像, サムネイル) のリストで返す"""
    slides = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
        for page in pdf:
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            full = Image.open(BytesIO(pix.tobytes("png"))).convert("RGB")

            thumb = full.copy()
            ratio = THUMB_WIDTH / thumb.width
            thumb = thumb.resize((THUMB_WIDTH, int(thumb.height * ratio)))

            slides.append((full, thumb))
    return slides