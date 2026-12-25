"""Screen：画面类的基类。"""

from abc import ABC, abstractmethod
from collections.abc import Iterable

from control_switch.clients import ScreenMismatchError, Screenshot, TextMatcher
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
        """读出的字 text 对上 targets 里的哪一个，见 TextMatcher.match。"""
        return TextMatcher.match(text, targets)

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
