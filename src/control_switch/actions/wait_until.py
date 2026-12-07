"""一直截图，直到画面出现。"""

import time
from collections.abc import Callable

from control_switch.session import Session
from control_switch.verify import ImageChecker

from .capture import capture


def wait_until(
    sw: Session,
    condition: Callable[[ImageChecker], bool],
    what: str,
    interval: float | None = None,
    timeout: float = 60.0,
) -> ImageChecker:
    """一直截图，直到 condition(截图) 为真，返回那张截图。

    timeout: 最多等几秒，超时抛 TimeoutError。
    what: 在等什么，写进超时的报错里。
    interval: 两次截图之间等几秒，不给就用 sw.config.wait.interval（采集卡一秒能截几十帧，不等会一帧接一帧地识别，白占 CPU）。
    """
    deadline = time.monotonic() + timeout
    while True:
        image = capture(sw, what)
        if condition(image):
            return image
        if time.monotonic() >= deadline:
            raise TimeoutError(f"等了 {timeout} 秒，画面一直没有出现：{what}")
        time.sleep(sw.config.wait.interval if interval is None else interval)
