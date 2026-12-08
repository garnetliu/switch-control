"""按一下，确认这一下在指定的一小块画面上生效了没有，没生效就再按。"""

import logging
import time
from collections.abc import Callable

import cv2
import numpy as np

from control_switch.session import Session
from control_switch.types import Rect
from control_switch.verify import ImageChecker

from .capture import capture


def press_until_changed(
    sw: Session,
    action: Callable[[], None],
    region: Rect,
    what: str,
    interval: float | None = None,
    timeout: float | None = None,
) -> ImageChecker:
    """按一下 action，盯住 region 那一小块，一变化就立刻返回那张图；一直没变就隔 interval 再按。

    只确认这一下按生效了没有：生效（region 变了）就把这张图交回去，没生效（多半吞键）就补按。
    到没到目标、对不对，是调用点的事，不归这里管，也不为此抛错。
    region 一直没变（多半是手柄断了或者采集卡挂了）才抛 TimeoutError，防止无限空按。

    region: 盯哪一小块（会因这次操作而变的那块，别用整屏，背景的草、闪光、光标闪烁会误判成变了）。
    interval: region 一直没变时，隔几秒补按一次，不给就用 sw.config.press_interval；生效时立刻返回，不受它影响。
    timeout: region 最多几秒没变化，超时抛 TimeoutError；不给就用 sw.config.wait_timeout。
    """
    # region 灰度平均绝对差超过这个才算变了，采集卡有噪点，8 能滤掉
    threshold = 8.0
    timeout = sw.config.wait_timeout if timeout is None else timeout
    interval = sw.config.press_interval if interval is None else interval
    deadline = time.monotonic() + timeout
    base = capture(sw, what).crop(region, "gray", label=what)  # 操作前那块的基准，一直拿它比
    while True:
        action()
        retry_at = time.monotonic() + interval
        while True:
            image = capture(sw, what)
            if (
                float(np.mean(cv2.absdiff(base, image.crop(region, "gray", label=what))))
                >= threshold
            ):
                logging.debug(what)
                return image
            now = time.monotonic()
            if now >= deadline:
                raise TimeoutError(
                    f"按了 {timeout} 秒 {what} 那块画面一直没变化（手柄或采集卡可能坏了）"
                )
            if now >= retry_at:
                break  # interval 内没变 → 多半吞键 → 跳出去重按
            time.sleep(sw.config.capture_interval)
