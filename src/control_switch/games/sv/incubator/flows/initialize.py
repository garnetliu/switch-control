"""Initialize：看队伍和盒子，决定从哪一步开始。"""

import logging

from control_switch.flows import Flow
from control_switch.games.sv.flows import BackToMainMenu

from ..clients import IncubatorSwitch
from ..screens import Box, BoxChanged
from ..session import IncubatorSession
from ..types import Boxes, Cursor, Mon, TeamType
from .box_goto import BoxGoto
from .box_move_cursor import BoxMoveCursor
from .count_eggs import CountEggs
from .open_box import OpenBox
from .read_ability import ReadAbility
from .read_mon import ReadMon
from .read_species import ReadSpecies


class Initialize(Flow[IncubatorSession, IncubatorSwitch, str]):
    """退到主菜单打开盒子，看队伍是什么队伍、找到三个盒子、读亲代、数放蛋的盒子和队伍里的蛋，记在 switch 上。

    队伍是什么就去做什么：拿蛋队伍去 fetch，孵蛋队伍去 hatch；孵蛋队伍但没有蛋了，去 release。
    没有蛋但队伍里有孵完还没放回盒子的，也去 hatch，由它放回去。停在放蛋的盒子里。
    """

    # 往前看几个盒子找锚点
    ANCHOR_SEARCH = 3
    # 孵蛋队伍时亲代在锚点盒子的这一格，拿蛋队伍时在队伍第 1 行（见 SwapTeam）
    PARENT = Cursor("slots", 0, 1)

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch):
        super().__init__(sw, switch)

    def run(self) -> str:
        switch = self._switch
        BackToMainMenu(self._sw, self._switch).run()
        current = OpenBox(self._sw, self._switch).run()
        switch.team = self._read_team()
        switch.boxes = self._find_boxes(current, switch.team)
        logging.info(f"队伍是 {switch.team}，盒子是 {switch.boxes}")
        switch.parent = self._read_parent(switch.team)
        logging.info(f"亲代：{switch.parent}")
        BoxGoto(self._sw, self._switch, switch.boxes.egg).run()
        eggs = CountEggs(self._sw, self._switch).run()
        switch.eggs = len(eggs.slots) + eggs.party
        switch.eggs_in_party = eggs.party
        logging.info(
            f"放蛋的是盒子 {switch.boxes.egg}，盒子和队伍一共 {switch.eggs} 个蛋，队伍里 {eggs.party} 个"
        )
        if switch.team == TeamType.HATCH and switch.eggs == 0 and not self._hatched_in_party():
            return "release"
        return switch.team.value

    def _read_team(self) -> TeamType:
        """队伍前两只里有百变怪是拿蛋用的野餐队伍，没有是孵蛋队伍。"""
        for row in range(2):
            slot = Cursor("party", row, 0)
            BoxMoveCursor(self._sw, self._switch, slot).run()
            if not self.detect(Box(), required=True).occupied(slot):
                break
            species = ReadSpecies(self._sw, self._switch).run()
            logging.info(f"队伍第 {row} 行：{species}")
            if species == self._sw.config.ditto_name:
                return TeamType.FETCH
        return TeamType.HATCH

    def _read_parent(self, team: TeamType) -> Mon:
        """读亲代的全部：拿蛋队伍在队伍第 1 行，孵蛋队伍在锚点盒子 PARENT 那一格。"""
        if team == TeamType.FETCH:
            slot = Cursor("party", 1, 0)
        else:
            BoxGoto(self._sw, self._switch, self._switch.boxes.anchor).run()
            slot = self.PARENT
        BoxMoveCursor(self._sw, self._switch, slot).run()
        return ReadMon(self._sw, self._switch, full=True).run()

    def _hatched_in_party(self) -> bool:
        """队伍第 2 只有宝可梦：孵蛋队伍孵完一批还没放回盒子（中途停了）。"""
        slot = Cursor("party", 1, 0)
        BoxMoveCursor(self._sw, self._switch, slot).run()
        return self.detect(Box(), required=True).occupied(slot)

    def _find_boxes(self, current: str, team: TeamType) -> Boxes:
        """从名字是 current 的盒子开始往前看第一格，找到锚点盒子（放亲代和带队宝可梦的盒子），
        再往后换两个盒子，返回这三个盒子的名字。

        拿蛋队伍的锚点盒子第一格是带队的火焰之躯，孵蛋队伍的是从野餐队伍换下来的百变怪。
        往前看了 ANCHOR_SEARCH 个盒子都不是抛 RuntimeError。
        """
        controller = self._switch.controller
        name_bar = Cursor("other", 0, 0)
        for index in range(self.ANCHOR_SEARCH):
            if index > 0:
                BoxMoveCursor(self._sw, self._switch, name_bar).run()
                current = self.press_until(
                    lambda: controller.click("L", 0), BoxChanged(current)
                ).name()
            slot = Cursor("slots", 0, 0)
            BoxMoveCursor(self._sw, self._switch, slot).run()
            if self.detect(Box(), required=True).occupied(slot) and self._is_anchor(team):
                BoxMoveCursor(self._sw, self._switch, name_bar).run()
                egg = self.press_until(lambda: controller.click("R", 0), BoxChanged(current)).name()
                keep = self.press_until(lambda: controller.click("R", 0), BoxChanged(egg)).name()
                return Boxes(current, egg, keep)
        raise RuntimeError(
            f"队伍是 {team}，往前看了 {self.ANCHOR_SEARCH} 个盒子，第一格都不对，找不到锚点盒子"
        )

    def _is_anchor(self, team: TeamType) -> bool:
        """光标在盒子第一格时，这个盒子是不是锚点。蛋没有特性页，不会是锚点。"""
        species = ReadSpecies(self._sw, self._switch).run()
        if species == "蛋":
            return False
        if team == TeamType.FETCH:
            return "火焰之躯" in ReadAbility(self._sw, self._switch).run()
        return species == self._sw.config.ditto_name
