"""CountEggs：数盒子里和队伍里的蛋。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import Box
from ..session import IncubatorSession
from ..types import Cursor, Eggs
from .box_move_cursor import BoxMoveCursor


class CountEggs(Flow[IncubatorSession, IncubatorSwitch, Eggs]):
    """在盒子画面里数当前盒子里和队伍里的蛋。

    光标停在盒子格子上时，那一格弹出的名字标签会盖住正上方那一格；光标在盒子第 0 行
    （上面没有格子）或者格子外面时不动，在别的地方移到按键最少的、不挡格子的位置：
    第 1、2 行往上到第 0 行同一列；第 3、4 行往下到「一览」（第 0～2 列）或「搜寻」（第 3～5 列）。
    队伍按右出来落在盒子同一行第 0 列（第 5 行落在「一览」），所以队伍当第 0 列算：第 0～2 行到盒子第 0 行第 0 列，
    第 3～5 行到「一览」。
    """

    def run(self) -> Eggs:
        box = self.detect(Box(), required=True)
        cursor = box.cursor()
        if cursor.place != "other" and not (cursor.place == "slots" and cursor.row == 0):
            if cursor.row <= 2:
                target = Cursor("slots", 0, cursor.col)
            else:
                target = Cursor("other", 1 if cursor.col < 3 else 2, 0)
            BoxMoveCursor(self._sw, self._switch, target).run()
            box = self.detect(Box(), required=True)
        return box.eggs()
