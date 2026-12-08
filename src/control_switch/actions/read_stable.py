"""一直截图读，直到读到的结果稳定下来。"""

import time
from collections.abc import Callable
from typing import TypeVar

from control_switch.session import Session
from control_switch.verify import ImageChecker

from .capture import capture

T = TypeVar("T")


def read_stable(
    sw: Session,
    read: Callable[[ImageChecker], T | None],
    what: str,
    timeout: float | None = None,
) -> T:
    """一直截图读，直到同一个不是 None 的结果连着读到至少 3 次、并且保持了 0.4 秒，返回它。

    画面刚变的时候（比如盒子光标刚移到一格，右边的面板还没换）只看一帧会读到上一个画面的内容。
    只数次数不够：采集卡一秒能读几十次，同一帧还会读到两次，3 次连 0.1 秒都不到
    （真机上开盒子淡入的那几帧就读出了盒子编号）；botbase 一秒 7 帧左右，3 次大约 0.4 秒。
    timeout: 最多等几秒，还没稳定抛 TimeoutError；不给就用 sw.config.wait_timeout。
    """
    times = 3
    hold = 0.4
    timeout = sw.config.wait_timeout if timeout is None else timeout
    deadline = time.monotonic() + timeout
    value: T | None = None
    count = 0
    since = 0.0
    while True:
        current = read(capture(sw, what))
        now = time.monotonic()
        if current is None or current != value:
            value, count, since = current, 1, now
        else:
            count += 1
        if value is not None and count >= times and now - since >= hold:
            return value
        if now >= deadline:
            raise TimeoutError(f"等了 {timeout} 秒，读到的一直不稳定：{what}")
        time.sleep(sw.config.capture_interval)
