"""RestartGame：重启游戏。"""

import logging

from control_switch.config import BaseConfig
from control_switch.flows import Flow, RestartToTitle, ReturnToGame
from control_switch.screens import BlackScreen
from control_switch.session import Session


class RestartGame(Flow[Session[BaseConfig], None]):
    """关掉游戏再重新打开，直到开场画面变黑并停止按键。

    先回到游戏里：画面复位，没有打开游戏就抛 GameNotRunningError。
    再关掉游戏重开，等开场的彩色画面出现（RestartToTitle），然后一直按 A 到画面变黑。
    """

    def run(self) -> None:
        ReturnToGame(self._sw, self._device).run()
        RestartToTitle(self._sw, self._device).run()
        # 一直按 A，每按一下截一张图，画面变黑就停
        self._sw.press_until(
            self._device,
            lambda: self._device.controller.click("A", 0),
            BlackScreen(),
        )
        logging.info("画面变黑，停止按 A，游戏已重启")
