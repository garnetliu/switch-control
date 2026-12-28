"""Flow：流程类的基类。"""

import logging
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from typing import Literal, overload

from control_switch.clients import (
    RunFile,
    ScreenMismatchError,
    Screenshot,
    Switch,
    WaitTimeoutError,
)
from control_switch.config import BaseConfig
from control_switch.screens import Screen
from control_switch.session import Session

from .wait_timing import WaitTiming


class Flow[SessionT: Session[BaseConfig, RunFile], SwitchT: Switch, T](ABC):
    """一个跨画面的流程：构造时收 (sw, switch)，run() 执行。

    等画面（detect、wait_for、press_until）用这台机器的设备：每截一张图交给这次等的全部画面，
    留下这次等待截到的图，超时时连同等的全部画面的说明一起报错。
    超时、按键间隔这类参数写成子类的类属性，要换值就在子类里覆盖。
    """

    def __init__(self, sw: SessionT, switch: SwitchT) -> None:
        self._sw = sw
        self._switch = switch

    @abstractmethod
    def run(self) -> T:
        """执行这个流程。"""

    @overload
    def detect[ScreenT: Screen](self, *screens: ScreenT, required: Literal[True]) -> ScreenT: ...

    @overload
    def detect[ScreenT: Screen](
        self, *screens: ScreenT, required: bool = False
    ) -> ScreenT | None: ...

    def detect[ScreenT: Screen](self, *screens: ScreenT, required: bool = False) -> ScreenT | None:
        """看一眼现在是 screens 里的哪个画面（见 _detect_stable），返回它；都不是返回 None。

        required：这里必须认出来，都不是时抛 ScreenMismatchError，报错里写全部画面的说明，带着这次截到的图。
        """
        reached, screenshots = self._detect_stable(screens)
        if reached is None and required:
            expected = self._descriptions(screens)
            raise ScreenMismatchError(f"现在的画面不是：{expected}", expected, screenshots)
        return reached

    @overload
    def wait_for[R](self, *cases: tuple[Screen, Callable[[], R]], save: bool = False) -> R: ...

    @overload
    def wait_for[R](
        self, *cases: Screen | tuple[Screen, Callable[[], R]], save: bool = False
    ) -> R | None: ...

    def wait_for[R](
        self, *cases: Screen | tuple[Screen, Callable[[], R]], save: bool = False
    ) -> R | None:
        """一直截图，等 cases 里的画面；先等到哪个，有处理函数就调它，返回处理函数的结果。

        cases：画面，或者 (画面, 等到之后做什么)；只写画面的，等到了就返回 None。最多等第一个画面的 timeout 秒，
        超时抛 WaitTimeoutError，报错里写全部画面的说明，带着这次截到的全部图。
        两次截图之间等 config.capture_interval 秒。
        save：等到之后、调处理函数之前，把这次截到的全部图存下来（见 _save_waited）。
        """
        screens: list[Screen] = []
        # 和 screens 一一对应，只写了画面的是 None
        handlers: list[Callable[[], R] | None] = []
        for case in cases:
            screen, handle = case if isinstance(case, tuple) else (case, None)
            screens.append(screen)
            handlers.append(handle)
        timing = WaitTiming(type(self).__name__, screens)
        deadline = time.monotonic() + screens[0].timeout
        screenshots: list[Screenshot] = []
        while True:
            reached, taken = self._detect_stable(screens)
            screenshots.extend(taken)
            if reached is not None:
                timing.finish(reached, screenshots)
                if save:
                    self._save_waited(reached, screenshots)
                handle = handlers[screens.index(reached)]
                return None if handle is None else handle()
            if time.monotonic() >= deadline:
                timing.finish(None, screenshots)
                expected = self._descriptions(screens)
                raise WaitTimeoutError(
                    f"等了 {screens[0].timeout} 秒，没有等到：{expected}", expected, screenshots
                )
            self._sw.pause(self._sw.config.capture_interval)

    def press_until[ScreenT: Screen](
        self, action: Callable[[], None], *screens: ScreenT, save: bool = False
    ) -> ScreenT:
        """一直做 action（按键、推摇杆），直到等到 screens 里的一个画面，返回先等到的那个。

        先看一眼（见 _detect_stable，已经是了就不做），再做一次 action；做完之后 screens 里最短的 interval 秒里
        每隔 config.capture_interval 秒截一张，等到就返回，没等到就再做一次。
        最多 screens 里最长的 timeout 秒，超时抛 WaitTimeoutError，报错里写全部画面的说明，带着这次截到的全部图。
        save：等到之后把这次截到的全部图存下来（见 _save_waited）。
        """
        timeout = max(screen.timeout for screen in screens)
        interval = min(screen.interval for screen in screens)
        timing = WaitTiming(type(self).__name__, screens)
        deadline = time.monotonic() + timeout
        reached, screenshots = self._detect_stable(screens)
        while reached is None:
            action()
            timing.pressed()
            # 到了总超时就不再看了，不然会比 timeout 多等一整个 interval
            retry_at = min(time.monotonic() + interval, deadline)
            while True:
                reached, taken = self._detect_stable(screens)
                screenshots.extend(taken)
                if reached is not None or time.monotonic() >= retry_at:
                    break
                # 两次看画面之间等一下：采集卡一秒能截几十帧，不等会一帧接一帧地识别，白占 CPU
                self._sw.pause(self._sw.config.capture_interval)
            if reached is None and time.monotonic() >= deadline:
                timing.finish(None, screenshots)
                expected = self._descriptions(screens)
                raise WaitTimeoutError(
                    f"等了 {timeout} 秒，没有等到：{expected}", expected, screenshots
                )
        timing.finish(reached, screenshots)
        if save:
            self._save_waited(reached, screenshots)
        return reached

    def _save_waited(self, reached: Screen, screenshots: list[Screenshot]) -> None:
        """把等到 reached 为止截到的全部图存进这次运行的目录下的 <机器名>/screenshots/<时间>-<等到的画面>/。"""
        folder = self._sw.save_screenshots(
            self._switch.name, "screenshots", reached.description, screenshots
        )
        logging.info(
            f"等到了{reached.description}，这次截到的 {len(screenshots)} 张图存在 {folder}"
        )

    def _detect_stable[ScreenT: Screen](
        self, screens: Sequence[ScreenT]
    ) -> tuple[ScreenT | None, list[Screenshot]]:
        """看一眼现在是 screens 里的哪个画面，返回（这个画面，没有是 None；这次截到的图）。

        截一张图交给每个画面；有画面满足了、还没连续满足够自己的 stable_count 张，就隔 config.capture_interval 接着截，
        直到有一个满足够了（返回它，几个同时够了取排在前面的），或者一个满足的都没有了（返回 None）。
        """
        # 和 screens 一一对应：已经连续满足了几张
        counts = [0] * len(screens)
        screenshots: list[Screenshot] = []
        while True:
            screenshot = self._grab()
            screenshots.append(screenshot)
            holding = False
            for index, screen in enumerate(screens):
                if not screen.matches(screenshot):
                    counts[index] = 0
                    continue
                counts[index] += 1
                if counts[index] >= screen.stable_count:
                    return screen, screenshots
                holding = True
            if not holding:
                return None, screenshots
            self._sw.pause(self._sw.config.capture_interval)

    def _grab(self) -> Screenshot:
        """用这台机器的采集卡截一张图。"""
        return Screenshot(self._switch.image_source.grab())

    @staticmethod
    def _descriptions(screens: Sequence[Screen]) -> str:
        return "、".join(screen.description for screen in screens)
