"""Screen：画面类的基类。"""

from abc import ABC, abstractmethod

from control_switch.clients import Screenshot


class Screen(ABC):
    """一个要等的画面：判断一张截图是不是它，带着等它最多多久、按键后多久补按。

    同一个画面有几种状态（某一项被选中、离开这个画面）时，放一个文件夹，每种状态一个类，互相继承。
    外面把对象交给 Session 的 detect、wait_for、press_until，它们每截一张图调一次 matches。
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

    def __init__(self) -> None:
        # 这一段连续满足是从哪张图的时间开始的
        self._holding_since: float | None = None

    @abstractmethod
    def _check(self, screenshot: Screenshot) -> bool:
        """这张截图满不满足这个类的条件，只看这一张。子类必须实现，只给 matches 用。"""

    def matches(self, screenshot: Screenshot) -> bool:
        """收一张图，返回等到了没有：_check 连续满足 stable_for 秒才算，中间有一张不满足就重新算。"""
        if not self._check(screenshot):
            self._holding_since = None
            return False
        if self._holding_since is None:
            self._holding_since = screenshot.time
        return screenshot.time - self._holding_since >= self.stable_for
