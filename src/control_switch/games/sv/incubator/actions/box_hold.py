from control_switch.actions import press_until, wait_until
from control_switch.types import Button

from .. import verify
from ..session import IncubatorSession


def box_hold(sw: IncubatorSession, button: Button) -> None:
    """按 button（MINUS 或 Y）直到进了选择模式，再等光标的箭头出来。

    拿起来时有一段动画，箭头会先消失，过一会儿顶着拿起来的宝可梦再出来；
    动画没放完就找光标会找不到（真机上按 Y 拿百变怪时出现过）。
    """
    press_until(
        sw, lambda: sw.controller.click(button, 0), verify.is_box_selecting, "盒子的选择模式"
    )
    wait_until(sw, lambda s: verify.box_cursor(s, sw.config) is not None, "拿起来之后光标的箭头")
