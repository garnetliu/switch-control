"""OpenMap：打开地图，放到最大。"""

from control_switch.clients import RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session

from ..screens import Map, MapMaxZoom


class OpenMap(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """野外按 Y 打开地图，按 ZR 放到最大，等地图放大完。要从野外开始。"""

    def run(self) -> None:
        controller = self._switch.controller
        self.press_until(lambda: controller.click("Y", 0), Map())
        self.press_until(lambda: controller.click("ZR", 0), MapMaxZoom())
