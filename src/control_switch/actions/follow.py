"""推摇杆、按路线走：一串推摇杆和按键，每一步之后等一会儿。不看画面。"""

import time
from collections.abc import Sequence
from typing import NamedTuple

from control_switch.session import Session
from control_switch.types import Button, Side


class Push(NamedTuple):
    """左摇杆推一下：x、y 是占满推的比例（y 正数向上），推 seconds 秒，推完再等 wait 秒。"""

    x: float
    y: float
    seconds: float
    wait: float = 0.0


class Press(NamedTuple):
    """按一下 button，按完等 wait 秒。"""

    button: Button
    wait: float


def push(sw: Session, side: Side, x: float, y: float, seconds: float) -> None:
    """摇杆推 seconds 秒再回中。x、y 是占满推的比例，-1 到 1，y 正数向上。"""
    full = sw.controller.STICK_MAX
    sw.controller.stick(side, round(full * x), round(full * y), seconds)


def follow(sw: Session, route: Sequence[Push | Press]) -> None:
    """按路线走：Push 是左摇杆推一下，Press 是按一下键，每一步之后等 wait 秒。"""
    for step in route:
        if isinstance(step, Push):
            push(sw, "LEFT", step.x, step.y, step.seconds)
            time.sleep(step.wait)
        else:
            sw.controller.click(step.button, step.wait)
