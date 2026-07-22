import streamlit as st
import test
import prompts
from PIL import Image
import test_text as t

st.title('台本作成テスト(gpt5.4 mini)')

# st.image("images/slide1.png")


file_path = st.file_uploader('', type=['png', 'jpg', 'jpeg'])
if file_path is not None:
    img = Image.open(file_path)
    st.image(img)
    

if st.button('1人用台本をつくる'):
    st.session_state.script1 = test.making_script(img)
    st.write("## 1人用台本")
    st.write(st.session_state.script1)

if st.button('補足文・質問文をつくる'):
    st.session_state.script2 = test.making_supplement(img, st.session_state.script1)
    st.write("## 質問文・補足文")
    st.write(st.session_state.script2)

if st.button('対話形式台本をつくる'):
    script3 = test.making_script2(img, st.session_state.script1, st.session_state.script2)
    st.write("## 対話形式台本")
    st.write(script3)


# サーバーエラー時のとき用
# if st.button('対話形式台本をつくる'):
#     script3 = test.making_script2(img, t.script1, t.supplement1)
#     st.write("## 対話形式台本")
#     st.write(script3)


