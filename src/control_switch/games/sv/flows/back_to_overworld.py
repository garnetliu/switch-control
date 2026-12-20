"""BackToOverworld：按 B 退回野外。"""

from control_switch.clients import Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.screens import Screen
from control_switch.session import Session

from ..screens import Overworld, Picnic
from .close_picnic import ClosePicnic


class BackToOverworld(Flow[Session[BaseConfig], Switch, None]):
    """一直按 B 退出菜单、对话框，直到回到野外；在野餐里先收起野餐（野餐里按 B 退不出去）。

    每次按之前先看一眼，到了就不按。哪些画面算到了写在 _arrivals，子类改它就能中途停在别的画面。
    最多等 _arrivals 里第一个画面的 timeout 秒，超时抛 WaitTimeoutError。
    """

    def run(self) -> None:
        self._back()

    def _arrivals(self) -> tuple[Screen, ...]:
        """到了哪些画面就停下。"""
        return (Overworld(),)

    def _back(self) -> Screen:
        """退到 _arrivals 里的一个画面，返回停在的那个。"""
        controller = self._switch.controller
        arrivals = self._arrivals()
        picnic = Picnic()
        while True:
            reached = self.press_until(lambda: controller.click("B", 0), *arrivals, picnic)
            if reached is not picnic:
                return reached
            ClosePicnic(self._sw, self._switch).run()
