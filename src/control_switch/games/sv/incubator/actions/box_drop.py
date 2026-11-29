from control_switch.flow import press_until

from .. import verify
from ..session import IncubatorSession


def box_drop(sw: IncubatorSession) -> None:
    """拿着宝可梦时按 A 放下，直到退出选择模式。"""
    press_until(
        sw, lambda: sw.click("A", 0), lambda s: not verify.is_box_selecting(s), "放下宝可梦"
    )
