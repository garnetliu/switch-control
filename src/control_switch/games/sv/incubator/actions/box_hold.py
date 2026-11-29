from control_switch.flow import press_until, wait_until
from control_switch.vision import ImageChecker

from .. import verify
from ..config import IncubatorConfig
from ..session import IncubatorSession


def box_hold(sw: IncubatorSession, button: str) -> None:
    """按 button（MINUS 或 Y）直到进了选择模式，再等光标的箭头出来。

    拿起来时有一段动画，箭头会先消失，过一会儿顶着拿起来的宝可梦再出来；
    动画没放完就找光标会找不到（真机上按 Y 拿百变怪时出现过）。
    """
    press_until(sw, lambda: sw.click(button, 0), verify.is_box_selecting, "盒子的选择模式")
    wait_until(sw, lambda s: _arrow_shown(s, sw.config), "拿起来之后光标的箭头")


def _arrow_shown(image: ImageChecker, config: IncubatorConfig) -> bool:
    """盒子画面里找得到光标的箭头。"""
    try:
        verify.box_cursor(image, config)
    except RuntimeError:
        return False
    return True
