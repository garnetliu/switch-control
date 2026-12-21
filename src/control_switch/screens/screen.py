"""Screen：画面类的基类。"""

import math
import unicodedata
from abc import ABC, abstractmethod
from collections.abc import Iterable

from control_switch.clients import ScreenMismatchError, Screenshot
from control_switch.types import Circle, Point


class Screen(ABC):
    """一个要等的画面：判断一张截图是不是它，带着等它最多多久、按键后多久补按。

    同一个画面有几种状态（某一项被选中、离开这个画面）时，放一个文件夹，每种状态一个类，互相继承。
    流程把对象交给 Flow 的 detect、wait_for、press_until，它们每截一张图调一次 matches。
    在这个画面上读东西写成画面类的方法，读的是认出这个画面的那张截图（screenshot）。
    出错存哪些图由 Session 管，画面类只判断。用完就扔，下次要用重新建。
    """

    # 这个画面是什么：超时的报错和存图时检查过的区域旁边写的说明
    description: str
    # 要连续满足多久才算等到，秒。0 是第一次满足就算
    stable_for: float = 0.0
    # 等这个画面最多几秒，超时抛 WaitTimeoutError
    timeout: float = 60.0
    # 按键之后最多看几秒画面，还没等到就补按（press_until 用）。要比画面出来的时间长，不然第一下生效了还补按
    interval: float = 0.3
    # 最近一张满足这个画面的截图，没满足过是 None
    _screenshot: Screenshot | None = None
    # 读出的字和目标的模糊匹配照上游 PokemonAutomation（OCR_TextMatcher.cpp 的 match_substring）。
    # 中文每个字瞎蒙对的概率（上游 Language.cpp）
    _RANDOM_MATCH_CHANCE = 0.01
    # 瞎读也能对上的概率取 log10，不大于它才算对上（上游 Pokemon_IvJudgeReader.h）
    _MAX_LOG10P = -1.40
    # 只留和最好的那个差不到它的（同上）
    _MAX_LOG10P_SPREAD = 0.50

    @abstractmethod
    def _check(self, screenshot: Screenshot) -> bool:
        """这张截图满不满足这个类的条件，只看这一张。子类必须实现，只给 matches 用。"""

    def matches(self, screenshot: Screenshot) -> bool:
        """这一张截图是不是这个画面，只看这一张。连续满足 stable_for 秒的计时在 Flow 里。是的话记下这张图。"""
        if not self._check(screenshot):
            return False
        self._screenshot = screenshot
        return True

    @property
    def screenshot(self) -> Screenshot:
        """认出这个画面的那张截图，读东西的方法都读它。还没认出来就用是写错了，抛 RuntimeError。"""
        if self._screenshot is None:
            raise RuntimeError(f"还没认出{self.description}，不能读上面的东西")
        return self._screenshot

    def _match_text[T: str](self, text: str, targets: Iterable[T]) -> T | None:
        """读出的字 text 对上 targets 里的哪一个：text 里含着它就算，OCR 读错字也能对上；
        对不上或者对上不止一个返回 None。比之前都去掉空白和标点、全角换成半角。

        targets 有几个时照上游：瞎读也能对上的概率够小、并且比别的明显更像的那一个。
        只有一个时没有别的可比，只看它自己：最多错一个字，一个字的要一字不差。
        """
        text = self._normalize(text)
        normalized = {target: self._normalize(target) for target in targets}
        for target, word in normalized.items():
            if text == word:
                return target
        if len(normalized) == 1:
            ((target, word),) = normalized.items()
            allowed = 0 if len(word) == 1 else 1
            return target if self._substring_distance(word, text) <= allowed else None
        log10ps: dict[T, float] = {}
        for target, word in normalized.items():
            matched = len(word) - self._substring_distance(word, text)
            if matched > 0:
                log10ps[target] = self._random_match_log10p(len(word), matched)
        passed = {target: p for target, p in log10ps.items() if p <= self._MAX_LOG10P}
        if not passed:
            return None
        best = min(passed.values())
        close = [target for target, p in passed.items() if p - best <= self._MAX_LOG10P_SPREAD]
        return close[0] if len(close) == 1 else None

    @staticmethod
    def _normalize(text: str) -> str:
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

    @staticmethod
    def _has_circle_at(
        circles: Iterable[Circle], center: Point, tolerance: tuple[float, float]
    ) -> bool:
        """circles 里有没有圆心离 center 左右不超过 tolerance[0]、上下不超过 tolerance[1] 的（比例坐标）。"""
        return any(
            abs(x - center[0]) <= tolerance[0] and abs(y - center[1]) <= tolerance[1]
            for (x, y), _ in circles
        )

    def _unreadable(self, what: str) -> ScreenMismatchError:
        """读东西的方法读不出 what 时抛的错，带着认出这个画面的那张截图。"""
        return ScreenMismatchError(
            f"在{self.description}上读不出{what}", self.description, [self.screenshot]
        )
