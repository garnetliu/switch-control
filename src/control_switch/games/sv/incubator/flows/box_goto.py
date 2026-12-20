"""BoxGoto：换到指定编号的盒子。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import Box, BoxChanged
from ..session import IncubatorSession
from ..types import Cursor
from .box_move_cursor import BoxMoveCursor


class BoxGoto(Flow[IncubatorSession, IncubatorSwitch, None]):
    """换到编号是 target 的盒子：光标先移到盒子名上，往近的那边按 L 或 R，一次换一个，换完读一次编号，按键被吞了就再按。

    光标在第 0 行的格子上时，格子上面弹出的名字标签（「偶叫獒 Lv.1」）会盖住盒子编号，所以先移到盒子名上。
    """

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, target: int):
        super().__init__(sw, switch)
        self._target = target

    def run(self) -> None:
        count = self._sw.config.box_count
        controller = self._switch.controller
        BoxMoveCursor(self._sw, self._switch, Cursor("other", 0, 0)).run()
        current = self.detect(Box(), required=True).number()
        while current != self._target:
            # 往右要换几个；最后一个盒子往右是第一个
            right = (self._target - current) % count
            button = "R" if right <= count - right else "L"
            changed = self.press_until(
                lambda key=button: controller.click(key, 0), BoxChanged(current)
            )
            current = changed.number()
