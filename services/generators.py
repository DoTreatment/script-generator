"""台本生成・修正（プロンプト組み立て）

- ①講義台本 / ③対話形式 … 文章を返す（generate）
- ②補足質問 … 「質問と補足の組」を構造化データで返す（generate_supplements）
- ①の修正 … revise（修正案の文章を返す）
"""
import copy
import json
import uuid

from PIL import Image

import prompts  # test_text.py を使っている場合: import test_text as prompts
from services.llm import ask


# =====================================================
# ① 講義台本 / ③ 対話形式（文章）
# =====================================================
# ステップ①は「あとから足せる簡潔な台本」が目的。prompts.prompt1 の末尾に足す
CONCISE_RULE = """
# 台本の分量
- 要点をおさえた簡潔な台本にする（スライドの内容を、短く話し言葉にする程度）
- 詳しい説明・具体例・補足は書かない（あとの工程で足すため）
"""


def format_conditions(conditions) -> str:
    """先生が入力した条件を、プロンプトに差し込む文章にする（空なら空文字）"""
    c = conditions or {}
    items = [
        ("授業の対象", c.get("target")),
        ("前提知識", c.get("prior")),
        ("強調したいこと・追加の指示", c.get("extra")),
        ("このスライドの前提（先生が訂正したもの）", c.get("premise")),
    ]
    lines = [f"- {label}：{v.strip()}" for label, v in items if v and v.strip()]
    if not lines:
        return ""
    return "\n# 先生からの条件（必ず反映する）\n" + "\n".join(lines) + "\n"


def format_context(context) -> str:
    """同じまとまりの前の台本・後ろのスライドを、プロンプトに差し込む文章にする"""
    if not context:
        return ""
    cur, prev, nxt = context["cur"], context["prev"], context["next"]
    lines = [
        "\n# スライドのつながり",
        f"- いま台本を作るのは「{cur}枚目」です。同じトピックを数枚で説明しているまとまりの一部です。",
    ]
    if prev:
        lines.append(
            "- 前のスライドの台本です。ここで説明済みの内容はくり返さず、自然につなげてください。"
        )
        for n, text in prev:
            lines.append(f"\n【{n}枚目の台本】\n{text}")
    if nxt:
        names = "、".join(f"{n}枚目" for n in nxt)
        lines.append(
            f"- 添付画像は、1枚目が{cur}枚目（台本を作る対象）、2枚目以降が後ろのスライド（{names}）です。"
            "後ろのスライドは、あとで別に台本を作ります。その内容はここでは説明せず、深入りしないでください。"
        )
    return "\n".join(lines) + "\n"


def _shrink(img: Image.Image, size: int = 960) -> Image.Image:
    small = img.copy()
    small.thumbnail((size, size))
    return small


def _build_script1(texts: dict, conditions=None, context=None) -> str:
    return (
        prompts.prompt1
        + "\n"
        + CONCISE_RULE
        + format_conditions(conditions)
        + format_context(context)
    )


def _build_script2(texts: dict, conditions=None, context=None) -> str:
    # texts["supplement1"] は、採用した組を format_supplements で文章にしたもの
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
{format_conditions(conditions)}
{prompts.prompt3}
"""


_TEXT_BUILDERS = {
    "script1": _build_script1,
    "script2": _build_script2,
}


def generate(
    step_key: str, img: Image.Image, texts: dict, conditions=None, context=None
) -> str:
    """文章を返すステップ（①③）の生成。texts は {step_key: 現在の本文}

    context（①のみ）: {"cur": 枚数, "prev": [(枚数, 台本)], "next": [枚数], "next_imgs": [画像]}
    """
    if step_key not in _TEXT_BUILDERS:
        raise ValueError(f"{step_key} は generate では作れません（②は generate_supplements）")
    prompt = _TEXT_BUILDERS[step_key](texts, conditions, context)
    imgs = img
    if step_key == "script1" and context and context.get("next_imgs"):
        imgs = [img] + [_shrink(i) for i in context["next_imgs"]]
    return ask(imgs, prompt)


def revise(img: Image.Image, current_text: str, instruction: str) -> str:
    """ユーザーの修正指示に従って、現在の本文を書き直した「修正案」を返す"""
    prompt = f"""
以下は授業スライドをもとに作成された文章です。

{current_text}

この文章を、次の修正指示に従って書き直してください。
指示にない部分はできるだけ変更しないでください。
段落の区切り（空行）は維持してください。
修正後の文章のみを出力してください。

【修正指示】
{instruction}
"""
    return ask(img, prompt)


# =====================================================
# ② 補足質問（質問と補足の組）
# =====================================================
_PAIR_PROPERTIES = {
    "question": {"type": "string"},
    "answer": {"type": "string"},
}

SUPPLEMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "topics": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                    "pairs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": _PAIR_PROPERTIES,
                            "required": ["question", "answer"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["topic", "pairs"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["topics"],
    "additionalProperties": False,
}

PAIR_SCHEMA = {
    "type": "object",
    "properties": _PAIR_PROPERTIES,
    "required": ["question", "answer"],
    "additionalProperties": False,
}


def _new_pair(question: str, answer: str, adopted: bool = True) -> dict:
    """id は、削除・作り直しをしてもUIのkeyがずれないようにするためのもの"""
    return {
        "id": uuid.uuid4().hex[:8],
        "question": question.strip(),
        "answer": answer.strip(),
        "adopted": adopted,
    }


def generate_supplements(
    img: Image.Image, script1: str, conditions=None
) -> list[dict]:
    """②を生成。次の形のリストを返す。

    [{"topic": "...", "pairs": [{"id", "question", "answer", "adopted"}, ...]}, ...]
    """
    prompt = f"""
あなたは大学授業の対話設計支援AIです。

以下は授業スライドをもとに作成された授業台本です。

{script1}

この台本と授業スライドをもとに、
授業を対話的にするための発言候補を生成してください。
{format_conditions(conditions)}
{prompts.prompt2}
"""
    raw = ask(img, prompt, schema=SUPPLEMENT_SCHEMA)
    data = json.loads(raw)

    topics = []
    for t in data.get("topics", []):
        pairs = [
            _new_pair(p["question"], p["answer"])
            for p in t.get("pairs", [])
            if p.get("question", "").strip() and p.get("answer", "").strip()
        ]
        if pairs:
            topics.append({"topic": t.get("topic", "").strip(), "pairs": pairs})
    return topics


def generate_extra_pair(
    img: Image.Image, script1: str, topic: dict, hint: str = "", conditions=None
) -> dict:
    """トピックに、質問と補足を1組追加する。

    hint に先生の意見・追加したい内容を入れると、それを反映して作る。
    空欄なら、同じトピックの他の組と重ならない切り口をAIが選ぶ。
    返り値は新しい組（新しいid、adopted=True）。
    """
    existing = "\n".join(
        f"- 質問：{p['question']}\n  補足：{p['answer']}" for p in topic["pairs"]
    ) or "（なし）"

    if hint.strip():
        hint_block = f"# 先生の意見・追加したい内容（これを反映して作る）\n{hint.strip()}"
    else:
        hint_block = (
            "# 先生の意見\n（指定なし。既存の組とは違う切り口で、"
            "初学者がつまずきやすい点を選ぶ）"
        )

    prompt = f"""
あなたは大学授業の対話設計支援AIです。

以下は授業スライドをもとに作成された授業台本です。

{script1}

トピック「{topic['topic']}」に、学習者の質問と教員の補足を1組だけ追加してください。
{format_conditions(conditions)}
{hint_block}

# このトピックにすでにある組（内容を重ねない）
{existing}

# 条件
- question：学習者の発言（疑問・確認・誤解・気づき・言い換えのいずれか。1文）
- answer：questionに直接答える教員の補足（2〜3文）
- 発言を「」で囲まない
- 指定されたJSON形式のみを出力する
"""
    raw = ask(img, prompt, schema=PAIR_SCHEMA)
    data = json.loads(raw)
    return _new_pair(data["question"], data["answer"])


REWRITE_SCHEMA = {
    "type": "object",
    "properties": {
        "topics": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                    "pairs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "question": {"type": "string"},
                                "answer": {"type": "string"},
                            },
                            "required": ["id", "question", "answer"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["topic", "pairs"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["topics"],
    "additionalProperties": False,
}


def rewrite_with_premise(
    img: Image.Image, script1: str, topics: list, premise: str, conditions=None
) -> list[dict]:
    """スライドの前提が違っていたとき、すべての質問と補足を、正しい前提で書き換える。

    採用のチェック・並び順・idはそのまま。書き換えた新しいtopicsを返す（元は変更しない）。
    """
    source = json.dumps(
        [
            {
                "topic": t["topic"],
                "pairs": [
                    {"id": p["id"], "question": p["question"], "answer": p["answer"]}
                    for p in t["pairs"]
                ],
            }
            for t in topics
        ],
        ensure_ascii=False,
        indent=2,
    )

    prompt = f"""
あなたは大学授業の対話設計支援AIです。

以下は授業スライドをもとに作成された授業台本です。

{script1}

下の「書き換え前」の質問と補足は、スライドの前提が少し違った状態で作られています。
先生が、正しい前提を教えてくれました。この前提に合わせて、すべての質問と補足を書き換えてください。
{format_conditions(conditions)}
# 正しい前提（必ず反映する）
{premise.strip()}

# 書き換え前
{source}

# 条件
- すべての組を、正しい前提に合わせて見直し、書き換える（前提に影響されない言い回しは残してよい）
- 組の数と順序を変えない。各組の id は、そのまま返す
- question：学習者の発言（1文）／answer：教員の補足（2〜3文）
- 発言を「」で囲まない
- トピック名にも前提のずれがあれば直す
- 指定されたJSON形式のみを出力する
"""
    raw = ask(img, prompt, schema=REWRITE_SCHEMA)
    data = json.loads(raw)

    new_by_id = {
        p["id"]: p for t in data.get("topics", []) for p in t.get("pairs", [])
    }
    new_titles = [t.get("topic", "").strip() for t in data.get("topics", [])]

    result = copy.deepcopy(topics)
    for ti, t in enumerate(result):
        if ti < len(new_titles) and new_titles[ti]:
            t["topic"] = new_titles[ti]
        for p in t["pairs"]:
            n = new_by_id.get(p["id"])
            if n and n.get("question", "").strip() and n.get("answer", "").strip():
                p["question"] = n["question"].strip()
                p["answer"] = n["answer"].strip()
    return result


def format_supplements(topics: list[dict]) -> str:
    """採用された組だけを、③のプロンプトに渡す文章にする。

    質問と補足を同じ組として並べるので、対応関係が保たれる。
    """
    blocks = []
    for t in topics:
        adopted = [p for p in t["pairs"] if p.get("adopted")]
        if not adopted:
            continue
        lines = [f"#### ＜{t['topic']}＞"]
        for p in adopted:
            lines.append(f"学習者：「{p['question']}」")
            lines.append(f"教員：「{p['answer']}」")
            lines.append("")
        blocks.append("\n".join(lines).rstrip())
    return "\n\n".join(blocks)


def count_pairs(topics: list[dict]) -> tuple[int, int]:
    """(採用数, 全体数)"""
    total = sum(len(t["pairs"]) for t in topics)
    adopted = sum(1 for t in topics for p in t["pairs"] if p.get("adopted"))
    return adopted, total
