"""孵蛋：飞到零区闸口走到空地，换成孵蛋队伍，一列一列地把蛋装进队伍绕圈孵，孵完放回原来那一列。

照 PokemonAutomation 的 hatch_eggs_at_zero_gate、do_egg_cycle_motion、handle_egg_hatching，
从 egg 脚本搬过来。只在开始时飞一次闸口，之后一直在空地上孵。
"""

import logging

from control_switch.actions import capture, press_until, wait_until
from control_switch.actions.follow import Press, Push, follow, push
from control_switch.games.sv import actions
from control_switch.games.sv import verify as sv_verify
from control_switch.verify import ImageChecker

from .. import verify
from ..actions import (
    box_goto,
    box_move_column,
    box_move_cursor,
    fly_to_gate,
    option_move,
    swap_team,
)
from ..config import IncubatorConfig
from ..session import IncubatorSession
from ..types import TeamType


def hatch(sw: IncubatorSession) -> str:
    """退回野外，飞到零区闸口走到空地，开盒子换成孵蛋队伍，再一列一列地孵：

    把放蛋的盒子里一列蛋装进队伍，退回野外绕圈孵完，开盒子把孵出来的放回那一列，再装下一列。
    最后一批孵完之后、开盒子之前下坐骑。每一列都孵完、队伍里的都放回盒子之后返回 "release"，这时停在放蛋的盒子里。

    进来时队伍里已经有蛋或孵出来的（上次孵到一半停的）：各列是从左往右孵的，它们是第一个有蛋的列的前一列，
    没有剩下有蛋的列就是最后一列；记进 sw.hatch_column，先孵完放回那一列。
    """
    config = sw.config
    actions.exit_to_overworld(sw)
    fly_to_gate(sw)
    # 骑上坐骑，往左后方走让人正对平台出去的路，转镜头，往前走 1 秒下平台。
    # 停在平台下面的空地上：从这里打开地图直接按 A 就能飞回闸口，转圈也不会卡住（真机上转了 45 秒）。
    # 以前走 2 秒到更远的空地，从那里飞不了
    follow(
        sw,
        (
            Press("PLUS", 0.8),
            Push(-1.0, -1.0, 0.4, 0.4),
            Press("L", 0.72),
            Push(0.0, 1.0, 1.0, 0.0),
        ),
    )
    actions.open_box(sw)
    if sw.team_type == TeamType.FETCH:
        swap_team(sw)

    box_goto(sw, sw.boxes.egg)
    # 光标移到盒子名上，不挡住格子，一张图看出哪些格子是蛋
    box_move_cursor(sw, "other", 0, 0)
    image = capture(sw, "放蛋的盒子里的蛋")
    eggs = verify.box_eggs(image, config)
    # 有蛋的列和这一列的蛋数，从左到右
    counts = [sum(1 for _, egg_col in eggs if egg_col == col) for col in range(config.box_columns)]
    columns = [(col, count) for col, count in enumerate(counts) if count > 0]

    # 上次孵到一半停的，队伍里装着的那一列是第一个有蛋的列的前一列，没有剩下有蛋的列就是最后一列
    sw.hatch_column = columns[0][0] - 1 if columns else config.box_columns - 1
    print(sw.hatch_column)
    if sw.eggs_in_party > 0:
        # 队伍里还有蛋：孵完放回去；盒子里没有剩下有蛋的列时这就是最后一批
        _hatch_column(sw, not columns)
    else:
        # 队伍里没有蛋，但第 2 个有宝可梦：孵完了还没放回去，直接放回去
        box_move_cursor(sw, "party", 1, 0)
        if verify.slot_has_pokemon(sw):
            logging.info(f"队伍里是孵出来还没放回去的，放回盒子第 {sw.hatch_column} 列")
            box_move_column(sw, ("party", 1, 0), ("slots", 0, sw.hatch_column))
            sw.hatch_column = sw.hatch_column - 1
        if not columns:
            # 一个蛋都不用孵：只退回野外下坐骑
            _hatch_party(sw, 0, True)

    for col, count in columns:
        logging.info(f"把盒子第 {col} 列的 {count} 个蛋装进队伍")
        box_move_column(sw, ("slots", 0, col), ("party", 1, 0))
        sw.hatch_column = col
        sw.eggs_in_party = count
        _hatch_column(sw, col == columns[-1][0])
    if sw.eggs != 0:
        logging.warning(
            f"都孵完了，但记的蛋数还剩 {sw.eggs} 个，改成 0（收蛋时按的 A 可能有没收下的）"
        )
    # 盒子里的蛋都孵完了：收蛋时数的是按了几次 A，有按了没收下的就会多记，不清零下一轮会少拿
    sw.eggs = 0
    logging.info("都孵完了，去放生")
    return "release"


def _hatch_column(sw: IncubatorSession, last: bool = False) -> None:
    """把队伍里的蛋孵完，放回放蛋的盒子第 sw.hatch_column 列，再把 sw.hatch_column 改回 -1。

    last 是 True 时这是最后一批，孵完下坐骑。
    """
    logging.info(f"队伍里还有 {sw.eggs_in_party} 个蛋，孵完放回盒子第 {sw.hatch_column} 列")
    _hatch_party(sw, sw.eggs_in_party, last)
    box_move_column(sw, ("party", 1, 0), ("slots", 0, sw.hatch_column))
    sw.hatch_column -= 1


def _hatch_party(sw: IncubatorSession, eggs: int, last: bool) -> None:
    """从盒子退回野外，把队伍里的 eggs 个蛋一个一个孵出来，再打开放蛋的盒子。

    last 是 True 时，孵完之后、开盒子之前按 PLUS 下坐骑（后面放生、开野餐都是走路的），eggs 是 0 也要下。
    eggs 是 0 而且 last 是 False 就什么都不做。
    """
    if eggs == 0 and not last:
        return
    actions.exit_to_overworld(sw)
    for left in range(eggs, 0, -1):
        logging.info(f"孵蛋，队伍里还有 {left} 个")
        sw.eggs_in_party = left
        # 每个蛋之前都把镜头转到人面对的方向，转完等 1 秒
        sw.controller.click("L", 1)
        _do_egg_cycle_motion(sw)
        _handle_egg_hatching(sw)
        sw.eggs -= 1
    if last:
        logging.info("都孵完了，下坐骑")
        sw.controller.click("PLUS", 0.8)
    sw.eggs_in_party = 0
    actions.open_box(sw)
    box_goto(sw, sw.boxes.egg)


def _do_egg_cycle_motion(sw: IncubatorSession) -> None:
    """骑着坐骑转圈：左摇杆往前推满、右摇杆往右推满、按住左摇杆，直到出现孵化的对话。

    转圈时撞上野生宝可梦进了战斗，就松开摇杆逃走，回到野外接着转。
    每隔 0.5 秒看一次，一次转了 600 秒还没孵出来抛 TimeoutError。不管怎样最后都把摇杆和按键松开。
    """
    config = sw.config
    full = sw.controller.STICK_MAX
    while True:
        sw.controller.press_stick("LEFT", 0, full)
        sw.controller.press_stick("RIGHT", full, 0)
        sw.controller.press("LSTICK")
        try:
            image = wait_until(
                sw,
                lambda s: sv_verify.is_dialog(s, config) or sv_verify.is_battle_menu(s, config),
                "孵化的对话",
                interval=0.5,
                timeout=600.0,
            )
        finally:
            sw.controller.release("LSTICK")
            sw.controller.release_stick("RIGHT")
            sw.controller.release_stick("LEFT")
        if not sv_verify.is_battle_menu(image, config):
            return
        _run_from_battle(sw)


def _run_from_battle(sw: IncubatorSession) -> None:
    """野生宝可梦的战斗里选「逃走」（第 3 行），一直按 A 过对话，直到回到野外。"""
    config = sw.config
    logging.info("转圈时遇到野生宝可梦，逃走")
    option_move(sw, lambda s: _battle_row(s, config), 4, 3, "战斗菜单选中的一项")
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: sv_verify.is_overworld(s, config) and not sv_verify.has_dialog_box(s, config),
        "逃走后回到野外",
        interval=1,
    )


def _battle_row(image: ImageChecker, config: IncubatorConfig) -> int | None:
    """战斗菜单（战斗、宝可梦、包包、逃走）选中的是第几行：看哪一行左边有渐变箭头，认不出返回 None。"""
    # 第 0 行箭头的位置，每往下一行加 0.0815
    rows = [
        row
        for row in range(4)
        if sv_verify.gradient_arrow(
            image,
            ((0.755, 0.645 + 0.0815 * row), (0.795, 0.715 + 0.0815 * row)),
            config,
            "战斗菜单箭头",
        )
    ]
    return rows[0] if len(rows) == 1 else None


def _handle_egg_hatching(sw: IncubatorSession) -> None:
    """蛋孵出来了：右摇杆往左推 0.76 秒把镜头转一下，一直按 A 过孵化的动画和对话，直到回到野外。"""
    config = sw.config
    logging.info("孵出了一个")
    push(sw, "RIGHT", -1.0, 0.0, 0.76)
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: sv_verify.is_overworld(s, config),
        "孵化结束回到野外",
    )
