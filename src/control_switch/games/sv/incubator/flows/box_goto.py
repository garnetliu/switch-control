"""BoxGoto：换到指定名字的盒子。"""

from control_switch.clients import FlowError
from control_switch.flows import Flow
from control_switch.types import Button

from ..clients import IncubatorSwitch
from ..screens import Box, BoxChanged
from ..session import IncubatorSession
from ..types import Cursor
from .box_move_cursor import BoxMoveCursor


class BoxGoto(Flow[IncubatorSession, IncubatorSwitch, None]):
    """换到名字是 target 的盒子：读出现在的盒子名，按现在的和 target 在 switch.boxes 里的先后，
    往右按 R、往左按 L，一次换一个，换完读一次名字，按键被吞了就再按。

    光标在第 0 行第 1～5 列的格子上时，格子上面弹出的名字标签（「偶叫獒 Lv.1」）会盖住盒子名，
    先往下移一格；第 0 列的标签在盒子名左边，盖不到。

    现在的或 target 不是 switch.boxes 里的三个盒子之一，或者换完名字不是 target，抛 FlowError。
    """

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, target: str):
        super().__init__(sw, switch)
        self._target = target

    def run(self) -> None:
        boxes = self._switch.boxes
        controller = self._switch.controller
        # 上一步刚按完键（放生、放下）时箭头可能还没出来，等它出来才算盒子画面
        box = Box()
        self.wait_for(box)
        cursor = box.cursor()
        if cursor.place == "slots" and cursor.row == 0 and cursor.col > 0:
            BoxMoveCursor(self._sw, self._switch, Cursor("slots", 1, cursor.col)).run()
            box = self.detect(Box(), required=True)
        current = box.name()
        if current not in boxes or self._target not in boxes:
            raise FlowError(
                f"现在的盒子「{current}」或要去的盒子「{self._target}」不在用到的三个盒子 {boxes} 里",
                self._grab(),
            )
        # 往右要换几个，负数是往左
        right = boxes.index(self._target) - boxes.index(current)
        button: Button = "R" if right > 0 else "L"
        for _ in range(abs(right)):
            current = self.press_until(
                lambda: controller.click(button, 0), BoxChanged(current)
            ).name()
        if current != self._target:
            raise FlowError(f"要去盒子「{self._target}」，换完是「{current}」", self._grab())
