"""做三明治的几个文件共用的：整个画面的范围、看一阵画面。"""

import time
from collections.abc import Callable

from control_switch.actions import capture
from control_switch.games.sv.session import SvSession
from control_switch.types import Rect
from control_switch.verify import ImageChecker

# 整个画面
FULL_SCREEN: Rect = ((0.0, 0.0), (1.0, 1.0))


def watch(
    sw: SvSession, condition: Callable[[ImageChecker], bool], seconds: float, what: str
) -> ImageChecker | None:
    """看画面最多 seconds 秒，condition 满足就返回那张截图；一直没满足返回 None，不报错。"""
    deadline = time.monotonic() + seconds
    while True:
        image = capture(sw, what)
        if condition(image):
            return image
        if time.monotonic() >= deadline:
            return None
        time.sleep(sw.config.capture_interval)
