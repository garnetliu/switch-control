"""CloseMainMenu：关掉主菜单。"""

from control_switch.clients import RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session

from ..screens import Overworld


class CloseMainMenu(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """主菜单开着时按 B，直到回到野外。"""

    def run(self) -> None:
        controller = self._switch.controller
        self.press_until(lambda: controller.click("B", 0), Overworld())
