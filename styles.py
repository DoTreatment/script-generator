"""見た目（トンマナ）：白基調 + マゼンタ #d0145a + やわらかいグレー文字"""

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700&display=swap');

.stApp, .stApp p, .stApp label, .stApp button, .stApp textarea, .stApp input {
  font-family: 'Noto Sans JP', 'Hiragino Sans', 'Yu Gothic', sans-serif;
}
.block-container { max-width: 100%; padding: 2rem 2.5rem 2rem; }

/* ---- ヘッダー ---- */
.eyebrow { font-size: 13px; font-weight: 700; color: #d0145a; }
.app-title { font-size: 28px; font-weight: 700; color: #26272b; margin: 4px 0 12px; }
.rule { display: flex; height: 2px; background: #e4e4e7; margin-bottom: 8px; }
.rule span { width: 220px; background: #26272b; }

/* ---- 左：スライド一覧 ---- */
.side-label { font-size: 14px; font-weight: 700; color: #6b6f7a; margin-bottom: 8px; }
.card { border: 1px solid #e4e4e7; background: #f7f7f8; border-radius: 10px; padding: 8px; margin-bottom: 6px; }
.card.small { display: flex; align-items: center; gap: 14px; }
.card.sel { background: #fff; border: 2px solid #d0145a; border-radius: 12px; padding: 10px;
            box-shadow: 0 4px 14px rgba(208,20,90,.10); }
.thumb { position: relative; background: #fff; border: 1px solid #e4e4e7; border-radius: 6px; overflow: hidden; }
.card.small .thumb { width: 128px; flex: none; }
.thumb img { display: block; width: 100%; height: auto; }
.badge { position: absolute; top: 5px; left: 5px; min-width: 22px; height: 22px; padding: 0 4px; box-sizing: border-box;
         display: flex; align-items: center; justify-content: center; background: #6b6f7a; color: #fff;
         font-size: 12px; font-weight: 700; border-radius: 6px; }
.card.sel .badge { top: 8px; left: 8px; min-width: 30px; height: 30px; background: #d0145a; font-size: 15px; border-radius: 8px; }
.cap { font-size: 13px; color: #6b6f7a; }
.card.sel .cap { margin-top: 8px; font-weight: 700; color: #d0145a; }

/* ---- ステップバー ---- */
.stepper { display: flex; align-items: center; gap: 16px; padding: 14px 22px; background: #f7f7f8;
           border: 1px solid #e4e4e7; border-radius: 12px; margin-bottom: 14px; }
.step { display: flex; align-items: center; gap: 12px; }
.step .circ { width: 36px; height: 36px; box-sizing: border-box; display: flex; align-items: center; justify-content: center;
              border-radius: 50%; font-size: 16px; font-weight: 700; border: 2px solid #c4c7ce; color: #6b6f7a; flex: none; }
.step .txt { display: flex; flex-direction: column; gap: 2px; }
.step .txt b { font-size: 15px; color: #6b6f7a; }
.step .txt i { font-size: 12px; font-style: normal; color: #6b6f7a; }
.step.cur .circ { background: #d0145a; border-color: #d0145a; color: #fff; }
.step.cur .txt b { color: #26272b; }
.step.cur .txt i { color: #d0145a; font-weight: 700; }
.step.done .circ { background: #fbe0ec; border-color: #d0145a; color: #d0145a; }
.step.done .txt b { color: #26272b; }
.line { flex: 1; height: 2px; background: #e4e4e7; border-radius: 1px; }
.line.on { background: #d0145a; }

.step-title { font-size: 20px; font-weight: 700; color: #26272b; padding-top: 6px; }

/* ---- 編集エリア ---- */
.stTextArea textarea { font-size: 16px; line-height: 2; color: #3a3c44; }
.stButton button { border-radius: 8px; font-weight: 700; }

/* ---- 比較画面 ---- */
.banner { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 10px 18px;
          background: #fdf2f6; border: 1px solid #f3cfde; border-radius: 10px; margin-bottom: 12px; }
.banner .lbl { font-size: 12px; font-weight: 700; color: #6b6f7a; margin-right: 12px; }
.banner .ins { font-size: 15px; font-weight: 700; color: #26272b; }
.legend { display: flex; align-items: center; gap: 18px; font-size: 12px; color: #4a4d57; white-space: nowrap; }
.legend span { display: flex; align-items: center; gap: 6px; }
.legend .sw-new { width: 18px; height: 12px; background: #fbe0ec; border-bottom: 2px solid #d0145a; box-sizing: border-box; }
.legend .sw-old { width: 18px; height: 12px; background: #efeff1; border-radius: 2px; }
.diff { border: 1px solid #d4d6dc; border-radius: 10px; overflow: hidden; background: #fff; margin-bottom: 12px; }
.diff .head, .diff .row { display: grid; grid-template-columns: 1fr 1fr; }
.diff .head { background: #f7f7f8; border-bottom: 1px solid #e4e4e7; }
.diff .head span { padding: 10px 24px; font-size: 13px; font-weight: 700; color: #6b6f7a; }
.diff .head span:first-child { border-right: 1px solid #e4e4e7; }
.diff .head span:last-child { color: #d0145a; }
.diff .cell { box-sizing: border-box; padding: 12px 24px 12px 21px; border-left: 3px solid transparent;
              border-bottom: 1px solid #f0f0f2; font-size: 15px; line-height: 1.9; color: #3a3c44; }
.diff .cell.l { border-right: 1px solid #e4e4e7; }
.diff .cell.l.chg { border-left-color: #9a9da6; }
.diff .cell.r.chg { border-left-color: #d0145a; }
.old { color: #6b6f7a; background: #efeff1; text-decoration: line-through; border-radius: 3px; padding: 1px 3px; }
.new { color: #26272b; background: #fbe0ec; border-bottom: 2px solid #d0145a; padding: 1px 3px; }
.hint { font-size: 13px; color: #6b6f7a; padding-top: 10px; }
"""
