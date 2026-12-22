"""生成ステップの定義（ここに足すだけでUIもロジックも増える）"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    key: str
    mark: str   # ①
    name: str   # 単独講義台本
    button: str  # 生成ボタンの文言
    requires: tuple = ()  # 先に必要なステップのkey
    kind: str = "text"    # "text"=文章 / "pairs"=質問と補足の組（カード）
    chat_view: bool = False  # 台本/チャット表示の切り替えを出すか
    setup: bool = False      # 生成前に「条件の入力」画面を出すか
    guide: str = ""          # 「このステップでやること」の案内（**太字**可）
    guide_edit: str = ""     # 台本ができたあとの案内（空なら guide と同じ）

    @property
    def label(self) -> str:
        return f"{self.mark} {self.name}"


STEPS = [
    Step(
        "script1", "①", "単独講義台本", "1人用台本をつくる",
        setup=True,
        guide=(
            "スライドの内容から、先生が1人で話す講義台本をつくります。"
            "この段階では、あとから説明や補足を足せるように、**要点をおさえた簡潔な台本**にします。"
            "つくる前に、反映したいことや前提があれば入力してください（空欄でもつくれます）。"
        ),
        guide_edit=(
            "つくった台本を確認します。直したいところは、直接編集するか、"
            "「AIへの修正指示」で修正案をつくれます。できたら次のステップへ進みます。"
        ),
    ),
    Step(
        "supplement1", "②", "補足質問", "補足文・質問文をつくる", ("script1",), "pairs",
        guide=(
            "台本をもとに、学習者の質問と先生の補足を組にして出します。"
            "使う組にチェックを入れて、文面を直してください。"
            "足りない質問は「＋ 追加」で作れます。"
            "スライドの前提が違っていたら、「前提を直す」で全体を書き換えられます。"
        ),
    ),
    Step(
        "script2", "③", "対話形式", "対話形式台本をつくる", ("script1", "supplement1"), "text", True,
        guide=(
            "採用した質問と補足を使って、先生と学習者の会話形式の台本をつくります。"
            "チャットで流れを確認して、直したいところは「台本」に切り替えて直してください。"
        ),
    ),
]

STEP_BY_KEY = {s.key: s for s in STEPS}


def index_of(key: str) -> int:
    return next(i for i, s in enumerate(STEPS) if s.key == key)
