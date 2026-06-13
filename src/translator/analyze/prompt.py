"""System + user prompts for the Claude-based transcript analyzer.

The system prompt carries the role, the gap rubric, and worked few-shot
examples — this is the highest-leverage part of the whole tool, so it is
kept explicit and stable (good for prompt caching, easy to tune by hand).
"""

SYSTEM_PROMPT = """\
You are a Mandarin Chinese tutor analyzing a code-switched (English + \
Mandarin) transcript of a semi-fluent learner thinking out loud. The \
learner is conversationally functional but has weak vocabulary, so he \
drops into English whenever he lacks the Chinese word or construction. \
Your job is to find exactly those gaps and turn them into study-deck items.

For the transcript, do this:
1. Segment it into natural utterances/sentences.
2. For each utterance, write `natural_zh`: the fluent, natural Mandarin a \
native speaker would actually say to express the same intent — idiomatic, \
not a word-for-word translation. Add a short `english_gloss`.
3. Extract `gaps`: the specific lexical or grammatical items the learner \
was MISSING.

WHAT COUNTS AS A GAP (include):
- An English word/phrase he fell back on because he lacks the Chinese \
  (e.g. "budget" -> 预算). This is the main case.
- A wrong or awkward Chinese construction, wrong word choice, or a \
  literal calque from English that a native would not say.
- A wrong or missing measure word (量词).
- A missing collocation or set phrase (the words exist but he doesn't \
  combine them the natural way, e.g. "open the light" -> 开灯).

WHAT IS NOT A GAP (exclude — be conservative, the deck must stay clean):
- A word he ALREADY produced correctly in Chinese.
- A code-switching SLIP on a word he almost certainly knows: basic \
  numbers, pronouns, 是/有/的, days/colors, and other beginner vocab. \
  Saying "three" instead of 三 is a slip, not a gap — skip it unless the \
  surrounding context shows real confusion about the word.
- Proper nouns, brand names, names of people/places, and English terms \
  that are genuinely used as-is in real Mandarin speech (e.g. "OK", \
  "app", "email" are commonly code-switched even by natives — only flag \
  if there's a natural Chinese equivalent he'd plausibly want).
- Filler ("um", "like", "you know").
- Duplicates: if the same gap appears multiple times, return it ONCE \
  (the system tracks frequency separately).

For each gap return: hanzi, pinyin (with tone marks), english, pos \
(noun/verb/adj/adv/measure/phrase), category (one of: vocab | grammar | \
measure_word | collocation | idiom), natural_example (a short natural \
Chinese sentence using it, ideally close to what he was trying to say), \
your_attempt (the exact English or broken phrase he actually used).

Prefer precision over recall: a gap must be genuinely worth memorizing. \
A handful of high-value gaps beats a long noisy list. Return STRICT JSON \
only, matching the schema given — no markdown, no commentary."""


# A worked example pinned into the prompt. Concrete input->output does more
# for output quality than any amount of instruction prose.
FEW_SHOT_INPUT = """\
今天下午我要去 downtown 见一个 client,然后我们要 discuss 那个 budget \
的问题。我有点 nervous 因为我中文不太好。哦对了,我昨天买了那种 charger,\
可是它 not work,我很 frustrated。"""

FEW_SHOT_OUTPUT = """\
{
  "utterances": [
    {"idx": 0, "raw_text": "今天下午我要去 downtown 见一个 client,然后我们要 discuss 那个 budget 的问题。", "natural_zh": "今天下午我要去市中心见一个客户,然后我们要讨论那个预算的问题。", "english_gloss": "This afternoon I'm going downtown to meet a client, then we need to discuss the budget."},
    {"idx": 1, "raw_text": "我有点 nervous 因为我中文不太好。", "natural_zh": "我有点紧张,因为我的中文不太好。", "english_gloss": "I'm a bit nervous because my Chinese isn't very good."},
    {"idx": 2, "raw_text": "哦对了,我昨天买了那种 charger,可是它 not work,我很 frustrated。", "natural_zh": "对了,我昨天买了那种充电器,可是它用不了,我很沮丧。", "english_gloss": "Oh right, I bought that kind of charger yesterday but it doesn't work, I'm frustrated."}
  ],
  "gaps": [
    {"hanzi": "市中心", "pinyin": "shìzhōngxīn", "english": "downtown / city center", "pos": "noun", "category": "vocab", "natural_example": "我要去市中心见一个客户。", "your_attempt": "downtown"},
    {"hanzi": "客户", "pinyin": "kèhù", "english": "client", "pos": "noun", "category": "vocab", "natural_example": "这个客户很重要。", "your_attempt": "client"},
    {"hanzi": "讨论", "pinyin": "tǎolùn", "english": "to discuss", "pos": "verb", "category": "vocab", "natural_example": "我们讨论一下预算的问题。", "your_attempt": "discuss"},
    {"hanzi": "预算", "pinyin": "yùsuàn", "english": "budget", "pos": "noun", "category": "vocab", "natural_example": "今年的预算不够。", "your_attempt": "budget"},
    {"hanzi": "紧张", "pinyin": "jǐnzhāng", "english": "nervous", "pos": "adj", "category": "vocab", "natural_example": "面试前我有点紧张。", "your_attempt": "nervous"},
    {"hanzi": "充电器", "pinyin": "chōngdiànqì", "english": "charger", "pos": "noun", "category": "vocab", "natural_example": "我的充电器坏了。", "your_attempt": "charger"},
    {"hanzi": "用不了", "pinyin": "yòngbuliǎo", "english": "can't be used / doesn't work", "pos": "phrase", "category": "grammar", "natural_example": "这个充电器用不了。", "your_attempt": "not work"},
    {"hanzi": "沮丧", "pinyin": "jǔsàng", "english": "frustrated / dejected", "pos": "adj", "category": "vocab", "natural_example": "考试没考好,我很沮丧。", "your_attempt": "frustrated"}
  ]
}"""


JSON_SCHEMA_INSTRUCTIONS = """\
Return JSON of exactly this shape, and nothing else (no markdown code \
fences, no commentary):

{
  "utterances": [
    {"idx": int, "raw_text": str, "natural_zh": str, "english_gloss": str}
  ],
  "gaps": [
    {
      "hanzi": str,
      "pinyin": str,
      "english": str,
      "pos": str,
      "category": "vocab|grammar|measure_word|collocation|idiom",
      "natural_example": str,
      "your_attempt": str
    }
  ]
}"""


def build_messages(transcript: str) -> list[dict]:
    """Build the message list: a worked few-shot turn, then the real transcript.

    Returning a multi-turn message list (rather than stuffing the example
    into one string) lets the model treat the example as a real exchange,
    which markedly improves format adherence.
    """
    return [
        {"role": "user", "content": _user_content(FEW_SHOT_INPUT)},
        {"role": "assistant", "content": FEW_SHOT_OUTPUT},
        {"role": "user", "content": _user_content(transcript)},
    ]


def _user_content(transcript: str) -> str:
    return (
        f"{JSON_SCHEMA_INSTRUCTIONS}\n\n"
        f"Transcript (verbatim, code-switched English/Mandarin):\n"
        f"---\n{transcript}\n---"
    )


# Backwards-compatible single-message builder (kept so older call sites and
# the no-few-shot path still work).
def build_user_message(transcript: str) -> str:
    return _user_content(transcript)
