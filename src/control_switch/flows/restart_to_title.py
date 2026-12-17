"""RestartToTitle：关掉游戏再重新打开，停在开场。"""

import logging

from control_switch.config import BaseConfig
from control_switch.screens import (
    CloseSoftwareDialog,
    CloseSoftwareDialogCloseSelected,
    GameOpening,
    UserPicker,
)
from control_switch.session import Session

from .flow import Flow
from .open_home import OpenHome


class RestartToTitle(Flow[Session[BaseConfig], None]):
    """关掉游戏再重新打开，等到开场的彩色画面出现为止，不按键进游戏。

    做法：按 HOME 到 HOME 菜单，按 Y 切换用户，要先关掉正在运行的软件，确认框默认选中「关闭」，按 A；
    关掉之后出现选用户的界面，按 A 用默认选中的用户，游戏就直接重新启动了。
    """

    def run(self) -> None:
        OpenHome(self._sw, self._device).run()
        self._sw.press_until(
            self._device,
            lambda: self._device.controller.click("Y", 0),
            CloseSoftwareDialog(),
        )
        # 「关闭」被选中了才按 A，关掉软件
        self._sw.wait_for(
            self._device,
            (CloseSoftwareDialogCloseSelected(), lambda: self._device.controller.click("A", 0)),
        )
        # 按 A 用默认选中的用户，游戏就直接重新启动了
        self._sw.wait_for(
            self._device,
            (UserPicker(), lambda: self._device.controller.click("A", 0)),
        )
        logging.info("游戏已关闭，重新启动")
        self._sw.wait_for(self._device, GameOpening())
