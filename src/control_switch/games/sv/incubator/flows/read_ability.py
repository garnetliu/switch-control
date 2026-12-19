"""ReadAbility：读光标所在宝可梦的特性。"""

from control_switch.flows import Flow

from ..screens import PanelAbility, PanelStatsPage
from ..session import IncubatorSession


class ReadAbility(Flow[IncubatorSession, str]):
    """面板不在能力页就按 PLUS 切过去，再读特性。蛋没有能力页。"""

    def run(self) -> str:
        controller = self._device.controller
        self.press_until(lambda: controller.click("PLUS", 0), PanelStatsPage())
        return self.read_value(PanelAbility())
