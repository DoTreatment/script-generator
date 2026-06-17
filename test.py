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
    model="gemini-2.5-flash",
    contents=[img, prompts.prompt1]
    )
    return script1.text
    #print(response.text)
    

