"""BoxHold：盒子里拿起宝可梦。"""

from functools import partial

from control_switch.flows import Flow
from control_switch.types import Button

from ..clients import IncubatorSwitch
from ..screens import Box, BoxSelecting
from ..session import IncubatorSession


class BoxHold(Flow[IncubatorSession, IncubatorSwitch, None]):
    """按 button（MINUS 或 Y）直到进了选择模式，再等光标的箭头出来。

    拿起来时有一段动画，箭头会先消失，过一会儿顶着拿起来的宝可梦再出来；动画没放完就找光标会找不到。
    """

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, button: Button):
        super().__init__(sw, switch)
        self._button: Button = button

    def run(self) -> None:
        controller = self._switch.controller
        self.press_until(partial(controller.click, self._button, 0), BoxSelecting())
        self.wait_for(Box())
