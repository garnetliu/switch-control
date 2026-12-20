"""MoveItem：把光标所在宝可梦的持有物移到另一只身上。"""

from control_switch.flows import Flow
from control_switch.games.sv.screens import Dialog

from ..clients import IncubatorSwitch
from ..screens import BoxCursorMoved, BoxSelecting
from ..session import IncubatorSession
from ..types import Cursor
from .box_drop import BoxDrop
from .box_goto import BoxGoto
from .box_move_cursor import BoxMoveCursor
from .switch_tab import SwitchTab


class MoveItem(Flow[IncubatorSession, IncubatorSwitch, None]):
    """把光标所在宝可梦的持有物移到 box 盒子 target 那一格的宝可梦身上，移完切回「整理」模式。

    「持有物」模式按 A 出菜单（移动、更换、收回、取消），选「移动」拿起持有物，
    翻到目标盒子，光标移到目标上按 A 放下。
    """

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, box: int, target: Cursor):
        super().__init__(sw, switch)
        self._box = box
        self._target = target

    def run(self) -> None:
        controller = self._switch.controller
        SwitchTab(self._sw, self._switch, 1).run()
        self.press_until(lambda: controller.click("A", 0), Dialog())
        # 光标默认在第 0 行「移动」
        self.press_until(lambda: controller.click("A", 0), BoxSelecting())
        self.wait_for(BoxCursorMoved(None))
        BoxGoto(self._sw, self._switch, self._box).run()
        BoxMoveCursor(self._sw, self._switch, self._target).run()
        BoxDrop(self._sw, self._switch).run()
        SwitchTab(self._sw, self._switch, 0).run()
