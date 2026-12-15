"""OpenAI呼び出しの共通部分（Streamlit非依存）"""
import base64
import os
from io import BytesIO

from openai import OpenAI
from PIL import Image

MODEL = "gpt-5.4-mini"

_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    return _client


def image_to_data_url(img: Image.Image) -> str:
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{b64}"


def ask(img: Image.Image, prompt: str) -> str:
    """スライド画像 + プロンプトを送って、テキストを返す"""
    response = _get_client().responses.create(
        model=MODEL,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_image", "image_url": image_to_data_url(img)},
                    {"type": "input_text", "text": prompt},
                ],
            }
        ],
    )
    return response.output_text