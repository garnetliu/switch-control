"""TextMatcher：OCR 读出来的字和目标比，读错字也能对上。"""

import math
import unicodedata
from collections.abc import Iterable


class TextMatcher:
    """读出来的一行字对上几个目标里的哪一个。

    几个目标里挑一个时，照上游 PokemonAutomation 的模糊匹配（OCR_TextMatcher.cpp 的 match_substring）。
    """

    # 下面三个数只在有几个目标、又没有一字不差的时候用
    # 中文每个字瞎蒙对的概率（上游 Language.cpp）
    _RANDOM_MATCH_CHANCE = 0.01
    # 瞎读也能对上的概率取 log10，不大于它才算对上（上游 Pokemon_IvJudgeReader.h）
    _MAX_LOG10P = -1.40
    # 只留和最好的那个差不到它的（同上）
    _MAX_LOG10P_SPREAD = 0.50

    @classmethod
    def match[T: str](cls, text: str, targets: Iterable[T]) -> T | None:
        """读出的字 text 对上 targets 里的哪一个：text 里含着它就算，OCR 读错字也能对上；
        对不上或者对上不止一个返回 None。比之前都去掉空白和标点、全角换成半角。

        targets 有几个时照上游：瞎读也能对上的概率够小、并且比别的明显更像的那一个。
        只有一个时没有别的可比，只看它自己：最多错一个字，一个字的要一字不差。
        """
        text = cls.normalize(text)
        normalized = {target: cls.normalize(target) for target in targets}
        for target, word in normalized.items():
            if text == word:
                return target
        if len(normalized) == 1:
            ((target, word),) = normalized.items()
            allowed = 0 if len(word) == 1 else 1
            return target if cls._substring_distance(word, text) <= allowed else None
        log10ps: dict[T, float] = {}
        for target, word in normalized.items():
            matched = len(word) - cls._substring_distance(word, text)
            if matched > 0:
                log10ps[target] = cls._random_match_log10p(len(word), matched)
        passed = {target: p for target, p in log10ps.items() if p <= cls._MAX_LOG10P}
        if not passed:
            return None
        best = min(passed.values())
        close = [target for target, p in passed.items() if p - best <= cls._MAX_LOG10P_SPREAD]
        return close[0] if len(close) == 1 else None

    @staticmethod
    def normalize(text: str) -> str:
        """全角换成半角，只留字母、数字和汉字。"""
        return "".join(char for char in unicodedata.normalize("NFKC", text) if char.isalnum())

    @staticmethod
    def _substring_distance(word: str, text: str) -> int:
        """word 在 text 里能对上的最小编辑距离，text 前后多出来的字不算距离。"""
        previous = list(range(len(word) + 1))
        best = len(word)
        for char in text:
            current = [0]
            for j, word_char in enumerate(word):
                current.append(
                    min(previous[j + 1] + 1, current[j] + 1, previous[j] + (char != word_char))
                )
            previous = current
            best = min(best, previous[-1])
        return best

    @classmethod
    def _random_match_log10p(cls, length: int, matched: int) -> float:
        """长 length 的词瞎读也能对上至少 matched 个字的概率，取 log10。"""
        p = cls._RANDOM_MATCH_CHANCE
        probability = sum(
            math.comb(length, k) * p**k * (1 - p) ** (length - k)
            for k in range(matched, length + 1)
        )
        return math.log10(probability)
