"""孵蛋：飞到零区闸口走到空地，换成孵蛋队伍，一列一列地把蛋装进队伍绕圈孵，孵完放回原来那一列。

照 PokemonAutomation 的 hatch_eggs_at_zero_gate、do_egg_cycle_motion、handle_egg_hatching，
从 egg 脚本搬过来。只在开始时飞一次闸口，之后一直在空地上孵。
"""

import logging

from control_switch.flow import capture, press_until, wait_until
from control_switch.games.sv import actions
from control_switch.games.sv import verify as sv_verify
from control_switch.types import Press, Push

from .. import verify
from ..actions import (
    box_drop,
    box_hold,
    box_move_column,
    box_move_cursor,
    box_turn,
    fly_to_gate,
)
from ..session import IncubatorSession
from ..types import TeamType


def hatch(sw: IncubatorSession) -> str:
    """退回野外，飞到零区闸口走到空地，开盒子换成孵蛋队伍，再一列一列地孵：

    把放蛋的盒子里一列蛋装进队伍，退回野外绕圈孵完，开盒子把孵出来的放回那一列，再装下一列。
    最后一列孵完之后、开盒子之前下坐骑。每一列都孵完、队伍里的都放回盒子之后返回 "release"，这时停在放蛋的盒子里。

    进来时队伍里已经有蛋或孵出来的（上次孵到一半停的）：先把队伍里的蛋孵完，放到盒子第一个空的列。
    """
    config = sw.config
    actions.exit_to_overworld(sw)
    fly_to_gate(sw)
    # 骑上坐骑，往左后方走让人背对观测站，转镜头，往前走下坡到空地
    sw.follow(
        (
            Press("PLUS", 0.8),
            Push(-1.0, -1.0, 0.4, 0.4),
            Press("L", 0.72),
            Push(0.0, 1.0, 2, 0.0),
        )
    )
    actions.open_box(sw)
    if sw.team_type == TeamType.FETCH:
        _to_hatch_team(sw)
        sw.team_type = TeamType.HATCH

    box_turn(sw, sw.boxes.egg)
    # 光标移到盒子名上，不挡住格子，一张图看出哪些格子是蛋、哪些格子有东西
    box_move_cursor(sw, "other", 0, 0)
    image = capture(sw, "放蛋的盒子里的蛋")
    eggs = verify.box_eggs(image, config)
    occupied = verify.box_occupied(image, config)
    # 有蛋的列和这一列的蛋数，从左到右
    counts = [sum(1 for _, egg_col in eggs if egg_col == col) for col in range(config.box_columns)]
    columns = [(col, count) for col, count in enumerate(counts) if count > 0]
    dismounted = False

    box_move_cursor(sw, "party", 1, 0)
    if verify.slot_has_pokemon(sw):
        empty = next(
            (
                col
                for col in range(config.box_columns)
                if all(slot_col != col for _, _, slot_col in occupied)
            ),
            None,
        )
        if empty is None:
            raise RuntimeError("队伍里除了带队的还有宝可梦，放蛋的盒子里没有空的一列放它们")
        logging.info(f"队伍里已经有 {sw.eggs_in_party} 个蛋，先孵完，放到盒子第 {empty} 列")
        _hatch_party(sw, sw.eggs_in_party, dismount=not columns)
        box_move_column(sw, ("party", 1, 0), ("slots", 0, empty))
        dismounted = not columns

    for col, count in columns:
        logging.info(f"把盒子第 {col} 列的 {count} 个蛋装进队伍")
        box_move_column(sw, ("slots", 0, col), ("party", 1, 0))
        # 最后一列孵完就下坐骑
        last = col == columns[-1][0]
        _hatch_party(sw, count, dismount=last)
        dismounted = last
        logging.info(f"孵出来的放回盒子第 {col} 列")
        box_move_column(sw, ("party", 1, 0), ("slots", 0, col))
    if not dismounted:
        # 一个蛋都没孵：开头骑上的坐骑也要下来
        _hatch_party(sw, 0, dismount=True)
    logging.info("都孵完了，去放生")
    return "release"


def _to_hatch_team(sw: IncubatorSession) -> None:
    """野餐队伍换成孵蛋队伍：队伍第一只（百变怪）和锚点盒子第 0 行第 0 列（带队的火焰之躯）交换，
    队伍里其余的（亲代）卸到锚点盒子第 1 列。"""
    logging.info("换成孵蛋队伍")
    box_turn(sw, sw.boxes.anchor)
    box_move_cursor(sw, "party", 0, 0)
    box_hold(sw, "Y")
    box_move_cursor(sw, "slots", 0, 0)
    box_drop(sw)
    box_move_column(sw, ("party", 1, 0), ("slots", 0, 1))


def _hatch_party(sw: IncubatorSession, eggs: int, dismount: bool) -> None:
    """从盒子退回野外，把队伍里的 eggs 个蛋一个一个孵出来，再打开放蛋的盒子。

    dismount 是 True 时，孵完之后、开盒子之前按 PLUS 下坐骑（最后一批蛋孵完时用，后面放生、开野餐都是走路的）。
    eggs 是 0 而且不用下坐骑就什么都不做。
    """
    if eggs == 0 and not dismount:
        return
    actions.exit_to_overworld(sw)
    for left in range(eggs, 0, -1):
        logging.info(f"孵蛋，队伍里还有 {left} 个")
        sw.eggs_in_party = left
        # 每个蛋之前都把镜头转到人面对的方向，转完等 1 秒
        sw.click("L", 1)
        _do_egg_cycle_motion(sw)
        _handle_egg_hatching(sw)
        sw.eggs -= 1
    sw.eggs_in_party = 0
    if dismount:
        logging.info("孵完了，下坐骑")
        sw.click("PLUS", 0.8)
    actions.open_box(sw)
    box_turn(sw, sw.boxes.egg)


def _do_egg_cycle_motion(sw: IncubatorSession) -> None:
    """骑着坐骑转圈：左摇杆往前推满、右摇杆往右推满、按住左摇杆，直到出现孵化的对话。

    每隔 0.5 秒看一次，等了 600 秒还没孵出来抛 TimeoutError。不管怎样最后都把摇杆和按键松开。
    """
    config = sw.config
    full = sw.controller.STICK_MAX
    sw.press_stick("LEFT", 0, full)
    sw.press_stick("RIGHT", full, 0)
    sw.press("LSTICK")
    try:
        wait_until(
            sw,
            lambda s: sv_verify.is_dialog(s, config),
            "孵化的对话",
            interval=0.5,
            timeout=600.0,
        )
    finally:
        sw.release("LSTICK")
        sw.release_stick("RIGHT")
        sw.release_stick("LEFT")


def _handle_egg_hatching(sw: IncubatorSession) -> None:
    """蛋孵出来了：右摇杆往左推 0.76 秒把镜头转一下，一直按 A 过孵化的动画和对话，直到回到野外。"""
    config = sw.config
    logging.info("孵出了一个")
    sw.push("RIGHT", -1.0, 0.0, 0.76)
    press_until(
        sw,
        lambda: sw.click("A", 0),
        lambda s: sv_verify.is_overworld(s, config),
        "孵化结束回到野外",
    )
