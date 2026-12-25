"""GoToPicnic：去野餐。"""

from control_switch.clients import RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session

from ..screens import MainMenu, Overworld, Picnic
from .open_picnic import OpenPicnic


class GoToPicnic(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """一直按 B 退出菜单、对话框，直到野餐、主菜单或者野外；每次按之前先看一眼，到了就不按。

    已经在野餐里就停下；到了主菜单或者野外就用 OpenPicnic 开野餐。
    """

    def run(self) -> None:
        controller = self._switch.controller
        picnic = Picnic()
        reached = self.press_until(
            lambda: controller.click("B", 0), picnic, MainMenu(), Overworld()
        )
        if reached is not picnic:
            OpenPicnic(self._sw, self._switch).run()
