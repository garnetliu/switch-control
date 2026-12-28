"""SwitchTab：切换盒子的模式。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import BoxTabSelected
from ..session import IncubatorSession


class SwitchTab(Flow[IncubatorSession, IncubatorSwitch, None]):
    """按 X 切到第 tab 个模式（0「整理」、1「持有物」、2「对战队伍」，按一下往后换一个），已经在了就不按。"""

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, tab: int):
        super().__init__(sw, switch)
        self._tab = tab

    def run(self) -> None:
        controller = self._switch.controller
        self.press_until(lambda: controller.click("X", 0), BoxTabSelected(self._tab))
