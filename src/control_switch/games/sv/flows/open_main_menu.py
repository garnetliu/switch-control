"""OpenMainMenu：打开主菜单。"""

from control_switch.clients import RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session

from ..screens import MainMenu


class OpenMainMenu(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """野外按 X，直到主菜单出来；主菜单已经开着就不按。"""

    def run(self) -> None:
        controller = self._switch.controller
        self.press_until(lambda: controller.click("X", 0), MainMenu())
