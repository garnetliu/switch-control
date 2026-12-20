"""CountEggs：数盒子里和队伍里的蛋。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import Box
from ..session import IncubatorSession
from ..types import Cursor, Eggs
from .box_move_cursor import BoxMoveCursor


class CountEggs(Flow[IncubatorSession, IncubatorSwitch, Eggs]):
    """在盒子画面里，光标先移到盒子名上不挡住格子，再数当前盒子里和队伍里的蛋。"""

    def run(self) -> Eggs:
        BoxMoveCursor(self._sw, self._switch, Cursor("other", 0, 0)).run()
        return self.detect(Box(), required=True).eggs()
