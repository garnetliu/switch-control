from control_switch.actions import press_until, wait_until

from .. import verify
from ..session import IncubatorSession
from ..types import Cursor
from .box_drop import box_drop
from .box_hold import box_hold
from .box_move_cursor import box_move_cursor


def box_move_column(sw: IncubatorSession, source: Cursor, target: Cursor) -> None:
    """光标移到一列最上面的 source，按减号、按 DDOWN 选到这一列最下面、按 A 拿起，放到 target。"""
    config = sw.config
    place, _, col = source
    bottom = config.party_rows - 1 if place == "party" else config.box_rows - 1
    box_move_cursor(sw, *source)
    box_hold(sw, "MINUS")
    press_until(
        sw,
        lambda: sw.controller.click("DDOWN", 0),
        lambda s: verify.box_cursor(s, config) == (place, bottom, col),
        "选到一列的最下面",
    )
    sw.controller.click("A", 0)
    # 拿起一整列后光标会从最下面跳回这一列最上面，跳之前就读位置会按错的起点算路线
    wait_until(sw, lambda s: verify.box_cursor(s, config) == source, "拿起之后光标回到这一列最上面")
    box_move_cursor(sw, *target)
    box_drop(sw)
