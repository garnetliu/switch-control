"""主菜单里把光标从任意位置移到指定的位置。"""

from control_switch.actions import press_until, wait_until
from control_switch.games.sv import verify
from control_switch.games.sv.session import SvSession
from control_switch.games.sv.types import MenuCursor


def main_menu_move(sw: SvSession, target: MenuCursor) -> None:
    """主菜单开着时，把光标从现在的位置移到 target，不按 A。

    主菜单是左右两列：左边是队伍和坐骑，右边是六行和「付费新增内容」。不在 target 那一列就先按左或右换过去
    （换过去落在哪一格由游戏定），再按上或下一格一格移，每按一下等光标换了位置再看。
    同一列里只按列内的顺序比：target 在下面就按下，在上面就按上，不走首尾相接的那条路。
    按了 limit 下还没到抛 RuntimeError：target 是队伍里没有宝可梦的格子时光标停不上去。
    """
    config = sw.config
    # 一列最多 7 个位置，换列一下，有余量
    limit = 16
    cursor = _read(sw)
    for _ in range(limit):
        if cursor == target:
            return
        if _is_left(cursor) != _is_left(target):
            button = "DLEFT" if _is_left(target) else "DRIGHT"
        else:
            button = "DDOWN" if _order(target) > _order(cursor) else "DUP"
        before = cursor
        image = press_until(
            sw,
            lambda key=button: sw.controller.click(key, 0),
            lambda s, last=before: verify.menu_cursor(s, config) not in (last, None),
            "主菜单的光标移一格",
            1,
        )
        moved = verify.menu_cursor(image, config)
        assert moved is not None
        cursor = moved
    if cursor != target:
        raise RuntimeError(f"主菜单的光标按了 {limit} 下还没到 {target}，现在在 {cursor}")


def _read(sw: SvSession) -> MenuCursor:
    """等主菜单的光标认得出来，返回它的位置。"""
    config = sw.config
    image = wait_until(sw, lambda s: verify.menu_cursor(s, config) is not None, "主菜单的光标")
    cursor = verify.menu_cursor(image, config)
    assert cursor is not None
    return cursor


def _is_left(cursor: MenuCursor) -> bool:
    """光标在左边那一列（队伍、坐骑）。"""
    return cursor.area in ("party", "ride")


def _order(cursor: MenuCursor) -> int:
    """光标在它那一列里从上往下数是第几个：坐骑、「付费新增内容」排在最后。"""
    return cursor.number if cursor.area in ("party", "row") else 6
