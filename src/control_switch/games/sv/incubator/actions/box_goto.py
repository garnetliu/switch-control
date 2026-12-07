from control_switch.games.sv import verify as sv_verify

from ..session import IncubatorSession
from .box_move_cursor import box_move_cursor


def box_goto(sw: IncubatorSession, target: int) -> None:
    """换到编号是 target 的盒子：光标先移到盒子名上，往近的那边按 L 或 R，一次换一个，每按一下读一次盒子编号，按键被吞了就再按。"""
    count = sw.config.box_count
    # 光标在第 0 行的格子上时，格子上面弹出的名字标签（「麒麟奇 Lv.1」）会盖住盒子编号，先移到盒子名上
    box_move_cursor(sw, "other", 0, 0)
    current = sv_verify.box_title(sw)
    while current != target:
        # 往右要换几个；最后一个盒子往右是第一个
        right = (target - current) % count
        sw.controller.click("R" if right <= count - right else "L", 0)
        current = sv_verify.box_title(sw)
