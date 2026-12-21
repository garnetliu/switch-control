"""Release：孵完一盒之后，查闪光、换亲代、放生、换回野餐队伍、存档。"""

import logging

from control_switch.clients import FlowError, Screenshot
from control_switch.flows import Flow, RestartGame
from control_switch.games.sv.flows import BackToOverworld, OpenMainMenu, SaveGame
from control_switch.games.sv.screens import Overworld

from ..clients import IncubatorSwitch
from ..screens import Box
from ..session import IncubatorSession
from ..types import Cursor, Judgement, Mon, TeamType
from .box_drop import BoxDrop
from .box_goto import BoxGoto
from .box_hold import BoxHold
from .box_move_cursor import BoxMoveCursor
from .read_mon import ReadMon
from .release_one import ReleaseOne
from .swap_parent import SwapParent
from .swap_team import SwapTeam


class Release(Flow[IncubatorSession, IncubatorSwitch, str]):
    """孵蛋队伍孵完之后，在盒子画面里开始，人骑着坐骑（孵蛋转圈骑上的，hatch 不下）：

    1. 放蛋的盒子里一只都没有：换回野餐队伍，下坐骑，存档，去拿蛋。
    2. 亲代用 switch 里记的（initialize 读的，换亲代后更新）。亲代的特性、六项、性格没有全和目标一样，就读放蛋的盒子里每一只的全部，
       找比亲代好的（比 Mon.matched）；全一样了就不用再换亲代，每一只只看种类和闪光，是闪光才读全部。
    3. 闪光的都要留，发通知。
       - 没有要留的，也不用换亲代，这次运行存过档：重启游戏回到上次存档（换回野餐队伍之后存的），去拿蛋。
       - 否则（包括这次运行还没存过档）：要换亲代就换，要留的放到留东西的盒子，其余的都放生，换回野餐队伍，下坐骑，存档，去拿蛋。
         重启回档时不用下坐骑：存档是下了坐骑之后存的。
    盒子里的蛋不读、不动。
    """

    # 下坐骑的动画几秒
    DISMOUNT_WAIT = 0.8

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch):
        super().__init__(sw, switch)

    def run(self) -> str:
        boxes = self._switch.boxes
        slots = self._occupied(boxes.egg)
        if not slots:
            logging.info("放蛋的盒子里没有宝可梦，换回野餐队伍去拿蛋")
            return self._finish()
        parent = self._switch.parent
        if parent is None:
            raise RuntimeError("还没有读亲代，要先跑 initialize")
        # initialize 读亲代和换上的新亲代都读了全部，matched 一定有
        assert parent.matched is not None
        read_all = parent.matched != self._sw.full_match
        mons = self._read_box(slots, read_all=read_all)

        better: tuple[Cursor, Mon] | None = None
        candidates = [
            (mon.matched, slot, mon)
            for slot, mon in mons
            if read_all
            and not mon.shiny
            and mon.matched is not None
            and mon.matched > parent.matched
        ]
        if candidates:
            _, slot, mon = max(candidates, key=lambda item: item[0])
            better = (slot, mon)
        keeps = [(slot, mon) for slot, mon in mons if mon.shiny]

        if better is None and not keeps and self._switch.saved:
            logging.info("没有闪光，也没有比亲代好的，重启游戏回档")
            self._restart()
            # 存档都是换回野餐队伍之后存的，回档后队伍是野餐队伍，放蛋的盒子是空的
            self._switch.team = TeamType.FETCH
            return TeamType.FETCH.value
        if better is not None:
            logging.info(f"换亲代：{better[1]}")
            SwapParent(self._sw, self._switch, better[0], parent, better[1]).run()
            self._switch.parent = better[1]
        if keeps:
            self._keep(keeps)
        BoxGoto(self._sw, self._switch, boxes.egg).run()
        kept = {slot for slot, _ in keeps}
        # 换亲代时换下来的旧亲代就在新亲代原来那一格，一起放生
        for slot, mon in mons:
            if slot in kept:
                continue
            BoxMoveCursor(self._sw, self._switch, slot).run()
            name = parent.name if better is not None and slot == better[0] else mon.name
            ReleaseOne(self._sw, self._switch, slot.col, name).run()
        return self._finish()

    def _occupied(self, box: str) -> list[Cursor]:
        """翻到 box 盒子，光标移到盒子名上（不挡住格子），看哪些格子有宝可梦或蛋。"""
        BoxGoto(self._sw, self._switch, box).run()
        BoxMoveCursor(self._sw, self._switch, Cursor("other", 0, 0)).run()
        occupied = self.detect(Box(), required=True).occupied_slots()
        return [Cursor("slots", row, col) for row, col in occupied]

    def _read_box(self, slots: list[Cursor], *, read_all: bool) -> list[tuple[Cursor, Mon]]:
        """读放蛋的盒子里 slots 这些格子，返回（格子，宝可梦），蛋不算。是闪光的发通知。

        read_all 是 False 时只读种类和闪光，闪光的才读全部。
        """
        BoxGoto(self._sw, self._switch, self._switch.boxes.egg).run()
        mons: list[tuple[Cursor, Mon]] = []
        for slot in slots:
            BoxMoveCursor(self._sw, self._switch, slot).run()
            mon = ReadMon(self._sw, self._switch, full=read_all).run()
            logging.info(f"第 {slot.row} 行第 {slot.col} 列：{mon}")
            if mon.name == "蛋":
                continue
            if mon.shiny:
                self._notify_shiny(mon)
            mons.append((slot, mon))
        return mons

    def _notify_shiny(self, mon: Mon) -> None:
        """光标在刚读完的闪光上、面板停在评定页时截一张图，连同性格、特性、几 V 发出去。"""
        ivs = sum(word == Judgement.BEST for word in mon.judgements)
        picture = Screenshot(self._switch.image_source.grab()).jpeg()
        self._sw.discord.send(
            f"{self._switch.name} 孵蛋孵出闪光{mon.name}（{mon.nature}，{mon.ability}，{ivs}V），"
            f"会放到盒子 {self._switch.boxes.keep}",
            everyone=True,
            image=picture,
        )

    def _keep(self, keeps: list[tuple[Cursor, Mon]]) -> None:
        """要留的一只只按 Y 拿起来，放到留东西的盒子的空格里。空格不够抛 FlowError。"""
        boxes = self._switch.boxes
        occupied = set(self._occupied(boxes.keep))
        config = self._sw.config
        empty = [
            Cursor("slots", row, col)
            for row in range(config.box_rows)
            for col in range(config.box_columns)
            if Cursor("slots", row, col) not in occupied
        ]
        if len(empty) < len(keeps):
            raise FlowError(
                f"盒子 {boxes.keep} 只有 {len(empty)} 个空格，放不下 {len(keeps)} 只闪光",
                self._grab(),
            )
        for (slot, mon), target in zip(keeps, empty, strict=False):
            logging.info(f"{mon.name} 放到盒子 {boxes.keep} 第 {target.row} 行第 {target.col} 列")
            BoxGoto(self._sw, self._switch, boxes.egg).run()
            BoxMoveCursor(self._sw, self._switch, slot).run()
            BoxHold(self._sw, self._switch, "Y").run()
            BoxGoto(self._sw, self._switch, boxes.keep).run()
            BoxMoveCursor(self._sw, self._switch, target).run()
            BoxDrop(self._sw, self._switch).run()

    def _restart(self) -> None:
        """重启游戏，等读完档回到野外。"""
        RestartGame(self._sw, self._switch).run()
        self.wait_for(Overworld())

    def _finish(self) -> str:
        """换回野餐队伍，翻到放蛋的盒子，退到野外下坐骑（开野餐要走路），打开主菜单存档，去拿蛋。

        野餐收的蛋放进最后看的那个盒子；换队伍停在锚点盒子，不翻回去蛋会放进锚点盒子。
        """
        SwapTeam(self._sw, self._switch).run()
        BoxGoto(self._sw, self._switch, self._switch.boxes.egg).run()
        BackToOverworld(self._sw, self._switch).run()
        logging.info("下坐骑")
        self._switch.controller.click("PLUS", self.DISMOUNT_WAIT)
        OpenMainMenu(self._sw, self._switch).run()
        SaveGame(self._sw, self._switch).run()
        self._switch.saved = True
        return TeamType.FETCH.value
