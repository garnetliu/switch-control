"""RestartGame：重启游戏。"""

import logging

from control_switch.flows import Flow, OpenHome, ReturnToGame
from control_switch.screens import CloseSoftwareDialog, CloseSoftwareDialogCloseSelected

from ..screens import BlackScreen, GameOpening, UserPicker


class RestartGame(Flow):
    """关掉游戏再重新打开，直到开场画面变黑并停止按键。

    先回到游戏里：画面复位，没有打开游戏就抛 ScreenMismatchError。
    做法：按 HOME 到 HOME 菜单，按 Y 切换用户，要先关掉正在运行的软件，确认框默认选中「关闭」，按 A；
    关掉之后出现选用户的界面，按 A 用默认选中的用户，游戏就直接重新启动了；
    等开场的彩色画面出现，再一直按 A 到画面变黑。
    """

    def run(self) -> None:
        ReturnToGame(self._sw, self._device).run()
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
        # 一直按 A，每按一下截一张图，画面变黑就停
        self._sw.press_until(
            self._device,
            lambda: self._device.controller.click("A", 0),
            BlackScreen(),
        )
        logging.info("画面变黑，停止按 A，游戏已重启")
