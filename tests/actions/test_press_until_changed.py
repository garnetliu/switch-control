"""control_switch.actions.press_until_changed：按一下，那块画面变了就返回，没变就补按。"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from control_switch.actions.press_until_changed import press_until_changed
from control_switch.device import Devices
from control_switch.session import Session
from control_switch.settings import build_settings
from control_switch.verify import ImageChecker

IMAGES = Path(__file__).resolve().parents[1] / "images"
ROUTE = (IMAGES / "路线上的界面-要走哪条路.jpg").read_bytes()
RESEARCHER = (IMAGES / "研究员问换不换.jpg").read_bytes()
REGION = ((0.0, 0.0), (0.5, 0.5))

SessionFactory = Callable[..., Any]


def is_researcher(image: ImageChecker) -> bool:
    """这张截图就是 RESEARCHER 那张图。"""
    return bool(np.array_equal(image.bgr, ImageChecker(RESEARCHER).bgr))


class ReactsAfter:
    """假采集卡：按够 n 次之前返回 before，按够 n 次之后返回 after（按了几次看 calls 的长度）。"""

    def __init__(self, before: bytes, after: bytes, calls: list[int], n: int) -> None:
        self.before, self.after, self.calls, self.n = before, after, calls, n

    def pixel_peek(self) -> bytes:
        """按够 n 次就返回变化后的图，否则返回原图。"""
        return self.after if len(self.calls) >= self.n else self.before

    def close(self) -> None:
        """什么都不做。"""


def make_reacting_session(
    make_session: SessionFactory, controller: Any, calls: list[int], n: int
) -> Any:
    """取图换成「按够 n 次才从 ROUTE 变成 RESEARCHER」的 Session，别的和 make_session 一样。"""
    config = make_session([ROUTE]).config
    screen = ReactsAfter(ROUTE, RESEARCHER, calls, n)
    return Session(config, build_settings({}), Devices(screen, controller, None))


def test_returns_at_once_when_region_changes_after_one_press(
    make_session: SessionFactory, controller: Any
) -> None:
    """按一下那块画面就变了：只按一次，立刻返回变化后的那张图。"""
    calls: list[int] = []
    sw = make_reacting_session(make_session, controller, calls, 1)
    image = press_until_changed(sw, lambda: calls.append(1), REGION, "按一下就变", interval=0.0)
    assert calls == [1]
    assert is_researcher(image)


def test_presses_again_until_the_region_changes(
    make_session: SessionFactory, controller: Any
) -> None:
    """前几下像被吞了（画面没变），一直补按，直到那块画面变了才返回。"""
    calls: list[int] = []
    sw = make_reacting_session(make_session, controller, calls, 3)
    image = press_until_changed(sw, lambda: calls.append(1), REGION, "吞了就重按", interval=0.0)
    assert len(calls) >= 3
    assert is_researcher(image)
