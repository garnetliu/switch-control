from control_switch.actions import press_until

from .. import verify
from ..session import IncubatorSession


def box_drop(sw: IncubatorSession) -> None:
    """拿着宝可梦时按 A 放下，直到退出选择模式。

    放下后有一段动画，这段时间底栏还是选择模式的样子；隔 0.3 秒就补按会多按一下 A，
    动画完了这一下会打开宝可梦的操作菜单（真机上交换百变怪和鸭嘴火兽时出现过），所以隔 1 秒才补按。
    """
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: not verify.is_box_selecting(s),
        "放下宝可梦",
        interval=1.0,
    )
