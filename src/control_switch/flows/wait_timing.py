"""WaitTiming：记一次等画面用了多久。"""

import logging
import time
from collections.abc import Sequence

from control_switch.clients import Screenshot
from control_switch.screens import Screen


class WaitTiming:
    """一次 wait_for 或者 press_until：按了几次、等到的画面第一次出现在什么时候，结束时用 logging.debug 写一行。

    时间都从第一次按完算；没有按键的从开始等算。画面用类名写，一个类名在日志里只有一种写法，方便统计。
    """

    def __init__(self, flow: str, screens: Sequence[Screen]) -> None:
        """flow 是哪个流程在等，screens 是同时等的全部画面。"""
        self._flow = flow
        self._screens = screens
        self._started = time.time()
        # 每一次按完的时间
        self._pressed: list[float] = []

    def pressed(self) -> None:
        """按完了一次。"""
        self._pressed.append(time.time())

    def finish(self, reached: Screen | None, screenshots: Sequence[Screenshot]) -> None:
        """等完了，写一行。reached 是等到的画面，超时是 None；screenshots 是这次截到的全部图。"""
        waited = "、".join(type(screen).__name__ for screen in self._screens)
        parts = [self._flow, f"等 {waited}"]
        if reached is None:
            parts.append("没等到")
        else:
            parts.append(f"等到 {type(reached).__name__}")
            parts.append(self._seen(screenshots, reached.stable_count))
        if self._pressed:
            presses = "、".join(f"{at - self._pressed[0]:.2f}" for at in self._pressed)
            parts.append(f"按了 {len(self._pressed)} 次：{presses}")
        logging.debug(" | ".join(parts))

    def _seen(self, screenshots: Sequence[Screenshot], stable_count: int) -> str:
        """等到的画面第一次出现在第几秒，和前一张还不是它的图是第几秒：真正出现在这两个时间之间。

        最后 stable_count 张图都是等到的画面，第一次出现是其中最早的一张。
        """
        start = self._pressed[0] if self._pressed else self._started
        first = len(screenshots) - stable_count
        text = f"出现 {screenshots[first].time - start:.2f}"
        if first > 0:
            text += f"，前一张 {screenshots[first - 1].time - start:.2f}"
        return f"{text}，确认 {screenshots[-1].time - start:.2f}"
