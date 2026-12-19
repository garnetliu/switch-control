"""SwitchTab：切换盒子的模式。"""

from control_switch.clients import Device
from control_switch.flows import Flow

from ..screens import BoxTabSelected
from ..session import IncubatorSession


class SwitchTab(Flow[IncubatorSession, None]):
    """按 X 切到第 tab 个模式（0「整理」、1「持有物」、2「对战队伍」，按一下往后换一个），已经在了就不按。"""

    def __init__(self, sw: IncubatorSession, device: Device, tab: int):
        super().__init__(sw, device)
        self._tab = tab

    def run(self) -> None:
        controller = self._device.controller
        self.press_until(lambda: controller.click("X", 0), BoxTabSelected(self._tab))
