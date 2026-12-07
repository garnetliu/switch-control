"""一直做动作，直到画面出现。"""

import logging
import time
from collections.abc import Callable

from control_switch.session import Session
from control_switch.verify import ImageChecker

from .capture import capture


def press_until(
    sw: Session,
    action: Callable[[], None],
    condition: Callable[[ImageChecker], bool],
    what: str,
    interval: float | None = None,
    timeout: float | None = None,
) -> ImageChecker:
    """一直做 action（按键、推摇杆），直到 condition(截图) 为真，返回那张截图。

    先做一次再看画面；做完之后 interval 秒里每隔 sw.config.capture_interval 秒看一次画面，满足就返回，没满足就再做一次。
    timeout: 最多等几秒，超时抛 TimeoutError；不给就用 sw.config.wait_timeout。
    what: 在等什么，写进超时的报错里。
    interval: 做完一次之后，最多看几秒画面再做下一次；不给就用 sw.config.press_interval。
    """
    timeout = sw.config.wait_timeout if timeout is None else timeout
    interval = sw.config.press_interval if interval is None else interval
    deadline = time.monotonic() + timeout
    while True:
        action()
        image = capture(sw, what)
        if condition(image):
            logging.debug(what)
            return image
        if time.monotonic() >= deadline:
            raise TimeoutError(f"等了 {timeout} 秒，画面一直没有出现：{what}")
        # 到了总超时就不再看了，不然会比 timeout 多等一整个 interval
        retry_at = min(time.monotonic() + interval, deadline)
        while time.monotonic() < retry_at:
            # 两次看画面之间等一下：采集卡一秒能截几十帧，不等会一帧接一帧地识别，白占 CPU
            time.sleep(sw.config.capture_interval)
            image = capture(sw, what)
            if condition(image):
                logging.debug(what)
                return image
