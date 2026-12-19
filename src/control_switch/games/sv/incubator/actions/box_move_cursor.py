import logging

from control_switch.actions import press_until, read_stable
from control_switch.types import Button

from .. import verify
from ..session import IncubatorSession
from ..types import Cursor


def _coordinates(cursor: Cursor) -> tuple[int, int]:
    """光标位置换成 (列, 行)：盒子格子是 (列, 行 0 到 4)，队伍是列 -1，
    盒子名是 (2, -1)，「一览」是 (1, 5)，「搜寻」是 (4, 5)。上下、左右都是 7 格一循环。"""
    place, row, col = cursor
    if place == "party":
        return -1, row
    if place == "slots":
        return col, row
    return ((2, -1), (1, 5), (4, 5))[row]


def _next_button(current: Cursor, target: Cursor) -> Button:
    """从 current 往 target 下一下该按哪个方向键，照 PokemonAutomation 的 BoxDetector::move_cursor：

    在队伍里时，目标也在队伍就上下按，不然先出队伍：目标列小于 3 往右，否则往左；
    不在队伍里就先上下移到目标那一行，再左右移到目标那一列，都按 7 格循环走近的那边。
    从盒子名、「一览」、「搜寻」出来落到哪一列会随之前光标所在的列变，所以每按一下都按实际位置重新决定。
    """
    current_x, current_y = _coordinates(current)
    target_x, target_y = _coordinates(target)
    if current_x == -1:
        if target_x == -1:
            return "DUP" if target_y < current_y else "DDOWN"
        return "DRIGHT" if target_x < 3 else "DLEFT"
    if current_y != target_y:
        return "DUP" if (current_y - target_y) % 7 <= 3 else "DDOWN"
    return "DLEFT" if (current_x - target_x) % 7 <= 3 else "DRIGHT"


def box_move_cursor(sw: IncubatorSession, place: str, row: int, col: int) -> None:
    """盒子画面里把光标移到队伍或盒子的某一格。place 是 "party"、"slots" 或 "other"。

    每按一下方向键都看光标动了没有，没动就再按，动了按新的位置决定下一下按什么。
    到了以后再读一次稳定的位置，不在目标上就接着移：真机上按了一下左，松开的报文没生效，
    光标一路滑到了队伍那一列（2026-12-08）。
    一共最多按光标能停的位置数那么多下，还没到抛 RuntimeError。
    """
    config = sw.config
    target: Cursor = (place, row, col)
    # 光标能停的位置：队伍、盒子格子、盒子名和「一览」「搜寻」
    max_presses = config.party_rows + config.box_rows * config.box_columns + 3
    presses = 0
    while True:
        # 上一步刚按完键光标可能还在动，读稳定了再看（拿起一整列后光标会从最下面跳回最上面）
        current = read_stable(sw, lambda s: verify.box_cursor(s, config), "盒子的光标")
        if current == target:
            return
        if presses >= max_presses:
            raise RuntimeError(f"光标按了 {max_presses} 下，还是没到 {target}，现在在 {current}")
        if presses:
            logging.warning(f"光标应该在 {target}，停下来在 {current}，接着移")
        while current != target and presses < max_presses:
            button = _next_button(current, target)
            image = press_until(
                sw,
                lambda key=button: sw.controller.click(key, 0),
                lambda s, last=current: verify.box_cursor(s, config) not in (None, last),
                "盒子的光标移一格",
            )
            presses += 1
            moved = verify.box_cursor(image, config)
            assert moved is not None
            current = moved
