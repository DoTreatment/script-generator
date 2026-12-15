#from google import genai
from openai import OpenAI
from PIL import Image
import os
import time
import services.prompts as prompts
import base64
from io import BytesIO

client = OpenAI(
    api_key = os.environ["OPENAI_API_KEY"]
)

#base64に変換しないと画像使えないので変換
def image_to_data_url(img):
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    image_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{image_base64}"

# img1 = Image.open("slide1.png") 

# 1人用台本作成
def making_script(img):
    image = image_to_data_url(img)

    response = client.responses.create(
        model="gpt-5.4-mini",
        input=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_image",
                        "image_url": image,
                    },
                    {
                        "type": "input_text",
                        "text": prompts.prompt1,
                    },
                ],
            }
        ],
    )

    return response.output_text   

def making_supplement(img, script1):
    image = image_to_data_url(img)

    prompt = f"""
あなたは大学授業の対話設計支援AIです。

以下は授業スライドをもとに作成された授業台本です。

{script1}

この台本と授業スライドをもとに、
授業を対話的にするための発言候補を生成してください。

{prompts.prompt2}
"""

    response = client.responses.create(
        model="gpt-5.4-mini",
        input=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_image",
                        "image_url": image,
                    },
                    {
                        "type": "input_text",
                        "text": prompt,
                    },
                ],
            }
        ],
    )

    return response.output_text

def making_script2(img, script1, supplement1):
    image = image_to_data_url(img)

    prompt = f"""
あなたは大学の情報系授業を行う講師です。

以下は授業スライドをもとに作成された
「一人用授業台本」と、
そこから発展させるための
「学生と先生の質問・補足発言」です。

{script1}

{supplement1}

以上の2つをもとに、
自然な対話形式の授業台本を作成してください。

{prompts.prompt3}
"""

    response = client.responses.create(
        model="gpt-5.4-mini",
        input=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_image",
                        "image_url": image,
                    },
                    {
                        "type": "input_text",
                        "text": prompt,
                    },
                ],
            }
        ],
    )

    return response.output_text