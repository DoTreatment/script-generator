"""台本生成・修正（プロンプト組み立て）"""
from PIL import Image

import services.prompts as prompts
from services.llm import ask


def _build_script1(texts: dict) -> str:
    return prompts.prompt1


def _build_supplement1(texts: dict) -> str:
    return f"""
あなたは大学授業の対話設計支援AIです。

以下は授業スライドをもとに作成された授業台本です。

{texts["script1"]}

この台本と授業スライドをもとに、
授業を対話的にするための発言候補を生成してください。

{prompts.prompt2}
"""


def _build_script2(texts: dict) -> str:
    return f"""
あなたは大学の情報系授業を行う講師です。

以下は授業スライドをもとに作成された
「一人用授業台本」と、
そこから発展させるための
「学生と先生の質問・補足発言」です。

{texts["script1"]}

{texts["supplement1"]}

以上の2つをもとに、
自然な対話形式の授業台本を作成してください。

{prompts.prompt3}
"""


_BUILDERS = {
    "script1": _build_script1,
    "supplement1": _build_supplement1,
    "script2": _build_script2,
}


def generate(step_key: str, img: Image.Image, texts: dict) -> str:
    """step_key のテキストを生成する。texts は {step_key: 現在の本文}"""
    prompt = _BUILDERS[step_key](texts)
    return ask(img, prompt)


def revise(img: Image.Image, current_text: str, instruction: str) -> str:
    """ユーザーの修正指示に従って、現在の本文を書き直す"""
    prompt = f"""
以下は授業スライドをもとに作成された文章です。

{current_text}

この文章を、次の修正指示に従って書き直してください。
指示にない部分はできるだけ変更しないでください。
修正後の文章のみを出力してください。

【修正指示】
{instruction}
"""
    return ask(img, prompt)