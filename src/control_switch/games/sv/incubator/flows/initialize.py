"""Initialize：看队伍和盒子，决定从哪一步开始。"""

import logging

from control_switch.clients import Device
from control_switch.flows import Flow
from control_switch.games.sv.flows import BackToMainMenu

from ..screens import PanelOccupied, PanelSpecies
from ..session import IncubatorSession
from ..types import Boxes, Cursor, Progress, TeamType
from .box_goto import BoxGoto
from .box_move_cursor import BoxMoveCursor
from .count_eggs import CountEggs
from .open_box import OpenBox
from .read_ability import ReadAbility


class Initialize(Flow[IncubatorSession, str]):
    """退到主菜单打开盒子，看队伍是什么队伍、找到三个盒子、数放蛋的盒子和队伍里的蛋，记进 progress。

    队伍是什么就去做什么：拿蛋队伍去 fetch，孵蛋队伍去 hatch；孵蛋队伍但没有蛋了，去 release。
    没有蛋但队伍里有孵完还没放回盒子的，也去 hatch，由它放回去。停在放蛋的盒子里。
    """

    # 往前看几个盒子找锚点
    ANCHOR_SEARCH = 3

    def __init__(self, sw: IncubatorSession, device: Device, progress: Progress):
        super().__init__(sw, device)
        self._progress = progress

    def run(self) -> str:
        progress = self._progress
        BackToMainMenu(self._sw, self._device).run()
        current = OpenBox(self._sw, self._device).run()
        progress.team = self._read_team()
        progress.boxes = self._find_boxes(current, progress.team)
        logging.info(f"队伍是 {progress.team}，盒子是 {progress.boxes}")
        BoxGoto(self._sw, self._device, progress.boxes.egg).run()
        eggs = CountEggs(self._sw, self._device).run()
        progress.eggs = len(eggs.slots) + eggs.party
        progress.eggs_in_party = eggs.party
        logging.info(
            f"放蛋的是盒子 {progress.boxes.egg}，盒子和队伍一共 {progress.eggs} 个蛋，队伍里 {eggs.party} 个"
        )
        if progress.team == TeamType.HATCH and progress.eggs == 0 and not self._hatched_in_party():
            return "release"
        return progress.team.value

    def _read_team(self) -> TeamType:
        """队伍前两只里有百变怪是拿蛋用的野餐队伍，没有是孵蛋队伍。"""
        for row in range(2):
            BoxMoveCursor(self._sw, self._device, Cursor("party", row, 0)).run()
            if not self.read_value(PanelOccupied()):
                break
            species = self.read_value(PanelSpecies())
            logging.info(f"队伍第 {row} 行：{species}")
            if species == self._sw.config.ditto_name:
                return TeamType.FETCH
        return TeamType.HATCH

    def _hatched_in_party(self) -> bool:
        """队伍第 2 只有宝可梦：孵蛋队伍孵完一批还没放回盒子（中途停了）。"""
        BoxMoveCursor(self._sw, self._device, Cursor("party", 1, 0)).run()
        return self.read_value(PanelOccupied())

    def _find_boxes(self, current: int, team: TeamType) -> Boxes:
        """从 current 开始往前看第一格，找到锚点盒子（放亲代和带队宝可梦的盒子），返回它和后面两个盒子。

        拿蛋队伍的锚点盒子第一格是带队的火焰之躯，孵蛋队伍的是从野餐队伍换下来的百变怪。
        往前看了 ANCHOR_SEARCH 个盒子都不是抛 RuntimeError。
        """
        count = self._sw.config.box_count
        for index in range(self.ANCHOR_SEARCH):
            if index > 0:
                # 前一个盒子；第一个盒子往前是最后一个
                current = (current - 2) % count + 1
                BoxGoto(self._sw, self._device, current).run()
            BoxMoveCursor(self._sw, self._device, Cursor("slots", 0, 0)).run()
            if self.read_value(PanelOccupied()) and self._is_anchor(team):
                return Boxes(current, current % count + 1, (current + 1) % count + 1)
        raise RuntimeError(
            f"队伍是 {team}，往前看了 {self.ANCHOR_SEARCH} 个盒子，第一格都不对，找不到锚点盒子"
        )

    def _is_anchor(self, team: TeamType) -> bool:
        """光标在盒子第一格时，这个盒子是不是锚点。蛋没有能力页，不会是锚点。"""
        species = self.read_value(PanelSpecies())
        if species == "蛋":
            return False
        if team == TeamType.FETCH:
            return "火焰之躯" in ReadAbility(self._sw, self._device).run()
        return species == self._sw.config.ditto_name
