"""SwapTeam：野餐队伍和孵蛋队伍互换。"""

import logging

from control_switch.clients import Device
from control_switch.flows import Flow

from ..session import IncubatorSession
from ..types import Cursor, Progress, TeamType
from .box_drop import BoxDrop
from .box_goto import BoxGoto
from .box_hold import BoxHold
from .box_move_cursor import BoxMoveCursor


class SwapTeam(Flow[IncubatorSession, None]):
    """按 progress.team 换队伍：野餐队伍换成孵蛋队伍，孵蛋队伍换成野餐队伍，换完改 progress.team。要在盒子画面里开始。

    先把队伍第一只和锚点盒子第 0 行第 0 列交换（百变怪和带队的火焰之躯）；
    换成孵蛋队伍时，队伍第二只（亲代）放进锚点盒子第 0 行第 1 列；换成野餐队伍时放回来。
    """

    def __init__(self, sw: IncubatorSession, device: Device, progress: Progress):
        super().__init__(sw, device)
        self._progress = progress

    def run(self) -> None:
        to_hatch = self._progress.team == TeamType.FETCH
        logging.info("换成孵蛋队伍" if to_hatch else "换成野餐队伍")
        BoxGoto(self._sw, self._device, self._progress.boxes.anchor).run()
        self._move(Cursor("party", 0, 0), Cursor("slots", 0, 0))
        if to_hatch:
            self._move(Cursor("party", 1, 0), Cursor("slots", 0, 1))
            self._progress.team = TeamType.HATCH
        else:
            self._move(Cursor("slots", 0, 1), Cursor("party", 1, 0))
            self._progress.team = TeamType.FETCH

    def _move(self, source: Cursor, target: Cursor) -> None:
        """光标移到 source，按 Y 拿起，移到 target，按 A 放下。"""
        BoxMoveCursor(self._sw, self._device, source).run()
        BoxHold(self._sw, self._device, "Y").run()
        BoxMoveCursor(self._sw, self._device, target).run()
        BoxDrop(self._sw, self._device).run()
