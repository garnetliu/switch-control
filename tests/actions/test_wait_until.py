"""control_switch.actions.wait_until：一直截图直到画面出现。"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from control_switch.actions.wait_until import wait_until
from control_switch.verify import ImageChecker

IMAGES = Path(__file__).resolve().parents[1] / "images"
ROUTE = (IMAGES / "路线上的界面-要走哪条路.jpg").read_bytes()
RESEARCHER = (IMAGES / "研究员问换不换.jpg").read_bytes()

SessionFactory = Callable[..., Any]


def is_researcher(image: ImageChecker) -> bool:
    """这张截图就是 RESEARCHER 那张图。"""
    return bool(np.array_equal(image.bgr, ImageChecker(RESEARCHER).bgr))


def never(image: ImageChecker) -> bool:
    return False


def always(image: ImageChecker) -> bool:
    return True


def test_wait_until_returns_immediately_when_first_image_matches(
    make_session: SessionFactory,
) -> None:
    """条件第一次就满足时立刻返回，只截了一张图。"""
    sw = make_session([RESEARCHER])
    image = wait_until(sw, always, "马上就有", timeout=1.0)
    assert is_researcher(image)
    assert len(sw.frames) == 1


def test_wait_until_returns_the_third_image_when_only_third_matches(
    make_session: SessionFactory,
) -> None:
    """第 3 张图才满足时，返回的是第 3 张，一共截了 3 张。"""
    sw = make_session([ROUTE, ROUTE, RESEARCHER])
    image = wait_until(sw, is_researcher, "第三张", timeout=1.0)
    assert is_researcher(image)
    assert len(sw.frames) == 3
    assert sw.frames[-1].data == RESEARCHER


def test_wait_until_raises_timeout_error_with_description(make_session: SessionFactory) -> None:
    """条件一直不满足时抛 TimeoutError，报错里有传进去的说明。"""
    sw = make_session([ROUTE])
    with pytest.raises(TimeoutError, match="永远等不到的画面"):
        wait_until(sw, never, "永远等不到的画面", timeout=0.2)
