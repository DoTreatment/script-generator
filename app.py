import streamlit as st
import test
import prompts
from PIL import Image

st.title('台本作成テスト(geminiAPI)')

# st.image("images/slide1.png")


file_path = st.file_uploader('', type=['png', 'jpg', 'jpeg'])
if file_path is not None:
    img = Image.open(file_path)
    st.image(img)
    script1 = test.making_script(img)

if st.button('1人用台本をつくる'):
    st.write("## 1人用台本")
    st.write(script1)
    script2 = test.making_script(img)

# if st.button('補足文・質問文をつくる'):
#     st.write("## 質問文・補足文")
#     st.write(script2)


