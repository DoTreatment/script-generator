from google import genai
from PIL import Image
import os
import time
import prompts

client = genai.Client(
    api_key = os.environ["GENAI_API_KEY"]
)

# img1 = Image.open("slide1.png") 

# 1人用台本作成
def making_script(img):
    script1 = client.models.generate_content(
    ##model="gemini-3.5-flash",
    model="gemini-3.5-flash",
    contents=[img, prompts.prompt1]
    )
    return script1.text
    #print(response.text)

def making_supplement(img,script1):

    prompt = f"""
              あなたは大学授業の対話設計支援AIです。
              以下は授業スライドをもとに作成された授業台本です。
              {script1}
              この台本と授業スライドをもとに、 授業を対話的にするための発言候補を生成してください。
              """
    
    supplement1 = client.models.generate_content(
    ##model="gemini-3.5-flash",
    model="gemini-3.5-flash",
    contents=[img, prompt, prompts.prompt2]
    )
    return supplement1.text
    #print(response.text)
    

def making_script2(img, script1, supplement1):

    prompt = f"""
            あなたは大学の情報系授業を行う講師です。
            以下は授業スライドをもとに作成された「一人用授業台本」と、そこから発展させるための「学生と先生の質問・補足発言」です。
            {script1}
            {supplement1}
            以上の2つをもとに、 自然な対話形式の授業台本を作成してください。
              """
    
    script2 = client.models.generate_content(
    ##model="gemini-3.5-flash",
    model="gemini-3.5-flash",
    contents=[img, prompt, prompts.prompt3]
    )
    return script2.text
    #print(response.text)