from control_switch.flow import press_until

from .. import verify
from ..session import IncubatorSession


def box_hold(sw: IncubatorSession, button: str) -> None:
    """按 button（MINUS 或 Y）直到进了选择模式。"""
    press_until(sw, lambda: sw.click(button, 0), verify.is_box_selecting, "盒子的选择模式")
