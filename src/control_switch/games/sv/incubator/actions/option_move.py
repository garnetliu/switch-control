from collections.abc import Callable

from control_switch.actions import read_stable
from control_switch.verify import ImageChecker

from ..session import IncubatorSession


def option_move(
    sw: IncubatorSession,
    read_row: Callable[[ImageChecker], int | None],
    options: int,
    target: int,
    what: str,
) -> None:
    """把一列上下选的选项（盒子的操作菜单、「是 / 否」确认框）的光标移到第 target 项。

    read_row 从截图读选中的是第几项（从 0 数），认不出返回 None；options 是一共几项；what 写进超时的报错里。
    读稳定的当前项，算出要按几下，连着按完上或下，再读稳定的项；不对就按差几下接着按，直到选对。
    选项上下是循环的（第 0 项往上是最后一项），往上、往下哪边按的次数少走哪边。
    按了 5 轮还不对抛 RuntimeError。
    """
    # 两下方向键之间等几秒：真机上操作菜单出来以后连按 4 下，0 到 0.3 秒都没丢，取 0.1 秒
    interval = 0.1
    rounds = 5
    current = read_stable(sw, read_row, what)
    for _ in range(rounds):
        if current == target:
            return
        down = (target - current) % options
        up = (current - target) % options
        button, presses = ("DUP", up) if up < down else ("DDOWN", down)
        for _ in range(presses):
            sw.controller.click(button, interval)
        current = read_stable(sw, read_row, what)
    if current != target:
        raise RuntimeError(f"{what}：按了 {rounds} 轮还没选到第 {target} 项，现在是第 {current} 项")
