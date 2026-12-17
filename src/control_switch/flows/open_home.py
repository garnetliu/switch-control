"""OpenHome：到 HOME 菜单。"""

from control_switch.config import BaseConfig
from control_switch.screens import HomeMenu
from control_switch.session import Session

from .flow import Flow


class OpenHome(Flow[Session[BaseConfig], None]):
    """按 HOME，直到认出 HOME 菜单；已经在 HOME 菜单就不按。超时抛 WaitTimeoutError。补按间隔和超时见 HomeMenu。"""

    def run(self) -> None:
        self._sw.press_until(
            self._device,
            lambda: self._device.controller.click("HOME", 0),
            HomeMenu(),
        )
