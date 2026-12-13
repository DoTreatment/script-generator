
import streamlit as st
import test
from PIL import Image
from io import BytesIO
import fitz  # PyMuPDF

st.title('講義台本作成システム')

# ① PDFアップロード
pdf_file = st.file_uploader(
    '講義スライド（PDF）をアップロード',
    type=['pdf']
)

if 'slide_results' not in st.session_state:
    st.session_state.slide_results = {}

if 'file_signature' not in st.session_state:
    st.session_state.file_signature = None

if pdf_file is not None:

    # PDFを読み込む
    pdf_bytes = pdf_file.getvalue()
    pdf = fitz.open(stream=pdf_bytes, filetype='pdf')

    # PDFの各ページを画像に変換
    images = []

    for page in pdf:
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        img = Image.open(BytesIO(pix.tobytes('png'))).convert('RGB')
        images.append(img)

    st.success(f'{len(images)}枚のスライドを読み込みました')

    # PDFが変更されたら結果を初期化
    signature = (pdf_file.name, len(pdf_bytes), hash(pdf_bytes))

    if signature != st.session_state.file_signature:
        st.session_state.slide_results = {}
        st.session_state.file_signature = signature

    # ② スライド選択
    selected_index = st.selectbox(
        '編集するスライドを選択',
        range(len(images)),
        format_func=lambda i: f'スライド{i + 1}'
    )

    img = images[selected_index]

    st.image(
        img,
        caption=f'スライド{selected_index + 1}',
        use_container_width=True
    )

    # ③ 生成結果の管理
    slide_key = selected_index

    if slide_key not in st.session_state.slide_results:
        st.session_state.slide_results[slide_key] = {
            'script1': '',
            'supplement1': '',
            'script2': ''
        }

    result = st.session_state.slide_results[slide_key]

    st.divider()

    # ④ 1人用講義台本
    st.subheader('① 1人用講義台本')

    if st.button('1人用台本をつくる'):
        with st.spinner('台本を生成しています...'):
            result['script1'] = test.making_script(img)

    if result['script1']:
        st.write(result['script1'])

    st.divider()

    # ⑤ 補足質問
    st.subheader('② 補足質問・発言候補')

    if st.button('補足文・質問文をつくる'):
        if not result['script1']:
            st.warning('先に1人用台本を生成してください。')
        else:
            with st.spinner('補足質問を生成しています...'):
                result['supplement1'] = test.making_supplement(
                    img, result['script1']
                )

    if result['supplement1']:
        st.write(result['supplement1'])

    st.divider()

    # ⑥ 対話形式台本
    st.subheader('③ 対話形式台本')

    if st.button('対話形式台本をつくる'):
        if not result['script1'] or not result['supplement1']:
            st.warning('先に①と②を生成してください。')
        else:
            with st.spinner('対話形式台本を生成しています...'):
                result['script2'] = test.making_script2(
                    img,
                    result['script1'],
                    result['supplement1']
                )

    if result['script2']:
        st.write(result['script2'])

else:
    st.info('講義スライドのPDFをアップロードしてください。')
