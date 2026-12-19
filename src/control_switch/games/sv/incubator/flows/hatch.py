"""Hatch：一列一列地把蛋装进队伍，转圈孵出来，再放回原来那一列。"""

import logging

from control_switch.clients import Device
from control_switch.flows import Flow
from control_switch.games.sv.flows import BackToOverworld
from control_switch.games.sv.screens import Overworld

from ..screens import PanelOccupied
from ..session import IncubatorSession
from ..types import Cursor, Progress, TeamType
from .box_goto import BoxGoto
from .box_move_column import BoxMoveColumn
from .box_move_cursor import BoxMoveCursor
from .count_eggs import CountEggs
from .go_to_hatching_spot import GoToHatchingSpot
from .open_box import OpenBox
from .ride_in_circles import RideInCircles
from .swap_team import SwapTeam


class Hatch(Flow[IncubatorSession, str]):
    """退回野外，飞到零之大门走到空地，开盒子换成孵蛋队伍，再一列一列地孵：

    把放蛋的盒子里一列蛋装进队伍，退回野外转圈孵完，开盒子把孵出来的放回那一列，再装下一列。
    最后一批孵完之后、开盒子之前下坐骑。每一列都孵完、队伍里的都放回盒子之后返回 release，这时停在放蛋的盒子里。

    进来时队伍里已经有蛋或孵出来的（上次孵到一半停的）：各列是从左往右孵的，它们是第一个有蛋的列的前一列（第 0 列的前一列是最后一列），
    没有剩下有蛋的列就是最后一列；先孵完放回那一列。
    """

    # 每个蛋转圈之前按 L 把镜头转到人面对的方向，转镜头的动画几秒
    CAMERA_WAIT = 1.0
    # 孵出来时右摇杆往左推几秒把镜头转一下（照 PokemonAutomation 的 handle_egg_hatching）
    HATCH_CAMERA_HOLD = 0.76
    # 下坐骑的动画几秒
    DISMOUNT_WAIT = 0.8

    def __init__(self, sw: IncubatorSession, device: Device, progress: Progress):
        super().__init__(sw, device)
        self._progress = progress

    def run(self) -> str:
        config = self._sw.config
        progress = self._progress
        BackToOverworld(self._sw, self._device).run()
        GoToHatchingSpot(self._sw, self._device).run()
        OpenBox(self._sw, self._device).run()
        if progress.team == TeamType.FETCH:
            SwapTeam(self._sw, self._device, progress).run()
        BoxGoto(self._sw, self._device, progress.boxes.egg).run()
        eggs = CountEggs(self._sw, self._device).run()
        # 有蛋的列和这一列的蛋数，从左到右
        counts = [
            sum(1 for _, col in eggs.slots if col == column) for column in range(config.box_columns)
        ]
        columns = [(column, count) for column, count in enumerate(counts) if count > 0]

        # 上次孵到一半停的，队伍里装着的那一列是第一个有蛋的列的前一列，第 0 列的前一列和没有剩下有蛋的列时都是最后一列
        first = columns[0][0] if columns else 0
        progress.hatch_column = (first - 1) % config.box_columns
        if progress.eggs_in_party > 0:
            # 队伍里还有蛋：孵完放回去；盒子里没有剩下有蛋的列时这就是最后一批
            self._hatch_column(last=not columns)
        else:
            # 队伍里没有蛋，但第 2 个有宝可梦：孵完了还没放回去，直接放回去
            BoxMoveCursor(self._sw, self._device, Cursor("party", 1, 0)).run()
            if self.read_value(PanelOccupied()):
                logging.info(f"队伍里是孵出来还没放回去的，放回盒子第 {progress.hatch_column} 列")
                self._put_back()
            if not columns:
                # 一个蛋都不用孵：只退回野外下坐骑
                self._hatch_party(0, last=True)

        for column, count in columns:
            logging.info(f"把盒子第 {column} 列的 {count} 个蛋装进队伍")
            BoxMoveColumn(
                self._sw, self._device, Cursor("slots", 0, column), Cursor("party", 1, 0)
            ).run()
            progress.hatch_column = column
            progress.eggs_in_party = count
            self._hatch_column(last=column == columns[-1][0])
        if progress.eggs != 0:
            logging.warning(f"都孵完了，但记的蛋数还剩 {progress.eggs} 个，改成 0")
        progress.eggs = 0
        logging.info("都孵完了，去放生")
        return "release"

    def _hatch_column(self, *, last: bool) -> None:
        """把队伍里的蛋孵完，放回放蛋的盒子第 hatch_column 列。last 是 True 时这是最后一批，孵完下坐骑。"""
        progress = self._progress
        logging.info(
            f"队伍里还有 {progress.eggs_in_party} 个蛋，孵完放回盒子第 {progress.hatch_column} 列"
        )
        self._hatch_party(progress.eggs_in_party, last=last)
        self._put_back()

    def _put_back(self) -> None:
        """队伍第 2 只起的那一列放回放蛋的盒子第 hatch_column 列，hatch_column 减 1。"""
        progress = self._progress
        BoxMoveColumn(
            self._sw,
            self._device,
            Cursor("party", 1, 0),
            Cursor("slots", 0, progress.hatch_column),
        ).run()
        progress.hatch_column -= 1

    def _hatch_party(self, eggs: int, *, last: bool) -> None:
        """从盒子退回野外，把队伍里的 eggs 个蛋一个一个孵出来，再打开盒子（停在放蛋的盒子）。

        last 是 True 时，孵完之后、开盒子之前按 PLUS 下坐骑（后面放生、开野餐都是走路的），eggs 是 0 也要下。
        eggs 是 0 而且 last 是 False 就什么都不做。
        """
        if eggs == 0 and not last:
            return
        progress = self._progress
        controller = self._device.controller
        BackToOverworld(self._sw, self._device).run()
        for left in range(eggs, 0, -1):
            logging.info(f"孵蛋，队伍里还有 {left} 个")
            progress.eggs_in_party = left
            controller.click("L", self.CAMERA_WAIT)
            RideInCircles(self._sw, self._device).run()
            logging.info("孵出了一个")
            controller.stick("RIGHT", -controller.STICK_MAX, 0, self.HATCH_CAMERA_HOLD)
            self.press_until(lambda: controller.click("A", 0), Overworld())
            progress.eggs -= 1
        if last:
            logging.info("都孵完了，下坐骑")
            controller.click("PLUS", self.DISMOUNT_WAIT)
        progress.eggs_in_party = 0
        # 盒子打开时停在上次离开的那个盒子，就是放蛋的盒子
        OpenBox(self._sw, self._device).run()
