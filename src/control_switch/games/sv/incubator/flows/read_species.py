"""ReadSpecies：读光标所在格子里的种类名。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import PanelAbility, PanelEgg, PanelNature
from ..session import IncubatorSession


class ReadSpecies(Flow[IncubatorSession, IncubatorSwitch, str]):
    """蛋返回「蛋」。面板在显示模型时按加号切到特性页，已经在特性页、性格页就不按，再读种类名。"""

    def run(self) -> str:
        controller = self._switch.controller
        page = self.press_until(
            lambda: controller.click("PLUS", 0), PanelEgg(), PanelAbility(), PanelNature()
        )
        if isinstance(page, PanelEgg):
            return "蛋"
        return page.species()
