"""生成ステップの定義（ここに足すだけでUIもロジックも増える）"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    key: str
    mark: str   # ①
    name: str   # 講義台本
    button: str  # 初回生成ボタンの文言
    requires: tuple = ()  # 先に必要なステップのkey

    @property
    def label(self) -> str:
        return f"{self.mark} {self.name}"


STEPS = [
    Step("script1", "①", "講義台本", "1人用台本をつくる"),
    Step("supplement1", "②", "補足質問", "補足文・質問文をつくる", ("script1",)),
    Step("script2", "③", "対話形式", "対話形式台本をつくる", ("script1", "supplement1")),
]

STEP_BY_KEY = {s.key: s for s in STEPS}


def index_of(key: str) -> int:
    return next(i for i, s in enumerate(STEPS) if s.key == key)
