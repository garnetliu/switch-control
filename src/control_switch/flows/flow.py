"""Flow：流程类的基类。"""

import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence

from control_switch.clients import Device, ScreenMismatchError, Screenshot, WaitTimeoutError
from control_switch.config import BaseConfig
from control_switch.screens import Screen, ValueScreen
from control_switch.session import Session


class Flow[SessionT: Session[BaseConfig], T](ABC):
    """一个跨画面的流程：构造时收 (sw, device)，run() 执行。

    等画面（detect、wait_for、press_until）用这台机器的设备：每截一张图交给这次等的全部画面，
    留下这次等待截到的图，超时时连同等的全部画面的说明一起报错。
    超时、按键间隔这类参数写成子类的类属性，要换值就在子类里覆盖。
    """

    def __init__(self, sw: SessionT, device: Device) -> None:
        self._sw = sw
        self._device = device

    @abstractmethod
    def run(self) -> T:
        """执行这个流程。"""

    def detect[ScreenT: Screen](self, *screens: ScreenT, required: bool = False) -> ScreenT | None:
        """截一张图交给每个画面，返回第一个满足的画面；都不满足返回 None。

        required：这里必须认出来，都不满足时抛 ScreenMismatchError，报错里写全部画面的说明，带着这张图。
        """
        reached, screenshot = self._detect_once(screens)
        if reached is None and required:
            expected = self._descriptions(screens)
            raise ScreenMismatchError(f"现在的画面不是：{expected}", expected, [screenshot])
        return reached

    def wait_for[R](self, *cases: Screen | tuple[Screen, Callable[[], R]]) -> R | None:
        """一直截图，等 cases 里的画面；先等到哪个，有处理函数就调它，返回处理函数的结果。

        cases：画面，或者 (画面, 等到之后做什么)；只写画面的，等到了就返回 None。最多等第一个画面的 timeout 秒，
        超时抛 WaitTimeoutError，报错里写全部画面的说明，带着这次截到的全部图。
        两次截图之间等 config.capture_interval 秒。
        """
        screens: list[Screen] = []
        # 和 screens 一一对应，只写了画面的是 None
        handlers: list[Callable[[], R] | None] = []
        for case in cases:
            screen, handle = case if isinstance(case, tuple) else (case, None)
            screens.append(screen)
            handlers.append(handle)
        deadline = time.monotonic() + screens[0].timeout
        screenshots: list[Screenshot] = []
        while True:
            reached, screenshot = self._detect_once(screens)
            screenshots.append(screenshot)
            if reached is not None:
                handle = handlers[screens.index(reached)]
                return None if handle is None else handle()
            if time.monotonic() >= deadline:
                expected = self._descriptions(screens)
                raise WaitTimeoutError(
                    f"等了 {screens[0].timeout} 秒，没有等到：{expected}", expected, screenshots
                )
            self._sw.pause(self._sw.config.capture_interval)

    def read_value[ValueT](self, screen: ValueScreen[ValueT]) -> ValueT:
        """等 screen 读出值（见 wait_for），返回读到的值。"""
        self.wait_for(screen)
        assert screen.value is not None
        return screen.value

    def press_until[ScreenT: Screen](
        self, action: Callable[[], None], *screens: ScreenT
    ) -> ScreenT:
        """一直做 action（按键、推摇杆），直到等到 screens 里的一个画面，返回先等到的那个。

        先截一张图看一眼（已经是了就不做），再做一次 action；做完之后第一个画面的 interval 秒里
        每隔 config.capture_interval 秒截一张，等到就返回，没等到就再做一次。
        最多第一个画面的 timeout 秒，超时抛 WaitTimeoutError，报错里写全部画面的说明，带着这次截到的全部图。
        """
        first = screens[0]
        deadline = time.monotonic() + first.timeout
        reached, screenshot = self._detect_once(screens)
        screenshots = [screenshot]
        while reached is None:
            action()
            # 到了总超时就不再看了，不然会比 timeout 多等一整个 interval
            retry_at = min(time.monotonic() + first.interval, deadline)
            while True:
                reached, screenshot = self._detect_once(screens)
                screenshots.append(screenshot)
                if reached is not None or time.monotonic() >= retry_at:
                    break
                # 两次看画面之间等一下：采集卡一秒能截几十帧，不等会一帧接一帧地识别，白占 CPU
                self._sw.pause(self._sw.config.capture_interval)
            if reached is None and time.monotonic() >= deadline:
                expected = self._descriptions(screens)
                raise WaitTimeoutError(
                    f"等了 {first.timeout} 秒，没有等到：{expected}", expected, screenshots
                )
        return reached

    def _detect_once[ScreenT: Screen](
        self, screens: Sequence[ScreenT]
    ) -> tuple[ScreenT | None, Screenshot]:
        """截一张图交给每个画面，返回（第一个满足的画面，没有就是 None；这张图）。

        每个画面都会收到这张图，不是第一个满足就不交给后面的（要连续满足多久的画面要每张都看）。
        """
        screenshot = Screenshot(self._device.image_source.grab())
        reached = [screen for screen in screens if screen.matches(screenshot)]
        return (reached[0] if reached else None), screenshot

    @staticmethod
    def _descriptions(screens: Sequence[Screen]) -> str:
        return "、".join(screen.description for screen in screens)
