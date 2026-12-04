"""control_switch.actions.press_until：一直做动作直到画面出现。"""

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from control_switch.actions.press_until import press_until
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


def test_press_until_returns_after_action_done_at_least_once(make_session: SessionFactory) -> None:
    """动作做了一次之后条件满足，返回那张图；条件在动作之前不满足。"""
    sw = make_session([ROUTE])
    calls: list[int] = []

    def action() -> None:
        calls.append(1)

    image = press_until(sw, action, lambda _: len(calls) >= 1, "做一次就行", interval=0.0)
    assert calls == [1]
    assert not is_researcher(image)


def test_press_until_acts_once_before_looking_even_when_already_satisfied(
    make_session: SessionFactory,
) -> None:
    """先做一次动作再看画面：条件一开始就满足，动作也做了一次，只做一次。"""
    sw = make_session([ROUTE])
    calls: list[int] = []
    press_until(sw, lambda: calls.append(1), always, "已经满足", interval=0.0)
    assert calls == [1]


def test_press_until_raises_timeout_error_when_never_satisfied(
    make_session: SessionFactory,
) -> None:
    """条件一直不满足时，动作做了不止一次，最后抛 TimeoutError，报错里有说明。"""
    sw = make_session([ROUTE])
    calls: list[int] = []
    with pytest.raises(TimeoutError, match="一直没反应"):
        press_until(
            sw,
            lambda: calls.append(1),
            never,
            "一直没反应",
            interval=0.05,
            timeout=0.3,
        )
    assert len(calls) > 1


def test_press_until_raises_timeout_error_at_timeout_even_when_interval_is_longer(
    make_session: SessionFactory,
) -> None:
    """防的是：做完一次动作后的 interval 秒里不检查总超时，比 timeout 多等了一整个 interval。

    文档写的是「timeout: 最多等几秒，超时抛 TimeoutError」，报错里也写「等了 timeout 秒」。
    这里 timeout 是 0.2 秒、interval 是 3 秒：应该在 timeout 附近抛错，而不是等满 3 秒。
    """
    sw = make_session([ROUTE])
    start = time.monotonic()
    with pytest.raises(TimeoutError, match="等了 0.2 秒"):
        press_until(sw, lambda: None, never, "等不到", interval=3.0, timeout=0.2)
    elapsed = time.monotonic() - start
    assert elapsed < 1.5, f"timeout 是 0.2 秒，实际等了 {elapsed:.2f} 秒"
