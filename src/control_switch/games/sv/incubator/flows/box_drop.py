"""BoxDrop：盒子里放下拿着的宝可梦。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import BoxSelectingGone
from ..session import IncubatorSession


class BoxDrop(Flow[IncubatorSession, IncubatorSwitch, None]):
    """拿着宝可梦时按 A 放下，直到退出选择模式。"""

    def run(self) -> None:
        controller = self._switch.controller
        self.press_until(lambda: controller.click("A", 0), BoxSelectingGone())
