import logging

from ..session import IncubatorSession
from ..types import TeamType
from .box_drop import box_drop
from .box_hold import box_hold
from .box_move_cursor import box_move_cursor
from .box_turn import box_turn


def swap_team(sw: IncubatorSession) -> None:
    """按 sw.team_type 换队伍：野餐队伍换成孵蛋队伍，孵蛋队伍换成野餐队伍，换完改 sw.team_type。

    先把队伍第一只和亲代盒子（锚点盒子）第 0 行第 0 列交换（百变怪和带队的火焰之躯）；
    换成孵蛋队伍时，队伍第二只起的那一列（亲代）放进亲代盒子第 1 列；
    换成野餐队伍时，亲代盒子第 1 列装回队伍第二只起的位置。
    """
    to_hatch = sw.team_type == TeamType.FETCH
    logging.info("换成孵蛋队伍" if to_hatch else "换成野餐队伍")
    box_turn(sw, sw.boxes.anchor)
    _move_pokemon(sw, ("party", 0, 0), ("slots", 0, 0))
    if to_hatch:
        _move_pokemon(sw, ("party", 1, 0), ("slots", 0, 1))
        sw.team_type = TeamType.HATCH
    else:
        _move_pokemon(sw, ("party", 0, 1), ("slots", 1, 0))
        sw.team_type = TeamType.FETCH


def _move_pokemon(
    sw: IncubatorSession, source: tuple[str, int, int], target: tuple[str, int, int]
) -> None:
    """光标移到 source，按 Y 拿起，移到 target，按 A 放下。"""
    box_move_cursor(sw, *source)
    box_hold(sw, "Y")
    box_move_cursor(sw, *target)
    box_drop(sw)
