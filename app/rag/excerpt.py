"""对已召回的手册页定位相关小节，展示原文，不额外调用生成模型。"""

import re

HEADING = re.compile(r"(?m)^[一二三四五六七八九十]+、[^\n]+")
SPACES = re.compile(r"\s+")


def _pairs(text: str) -> set[str]:
    text = re.sub(r"[^\w]", "", text.lower())
    return {text[i : i + 2] for i in range(len(text) - 1)}


def relevant_text(source: str, question: str, answer: str) -> str:
    headings = list(HEADING.finditer(source))
    if len(headings) < 2:
        return source
    candidates = []
    question_terms, answer_terms = _pairs(question), _pairs(answer)
    for i, match in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(source)
        body = SPACES.sub("", source[match.end() : end])
        terms = _pairs(match.group() + body)
        score = 2 * len(terms & question_terms) + len(terms & answer_terms)
        candidates.append((score, f"{match.group()}\n{body}"))
    score, excerpt = max(candidates, key=lambda pair: pair[0])
    return excerpt if score else source
