"""ReadAbility：读光标所在宝可梦的特性。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import PanelAbility
from ..session import IncubatorSession


class ReadAbility(Flow[IncubatorSession, IncubatorSwitch, str]):
    """面板不在特性页就按加号切过去，再读特性。蛋没有特性页。"""

    def run(self) -> str:
        controller = self._switch.controller
        page = self.press_until(lambda: controller.click("PLUS", 0), PanelAbility())
        return page.ability()
