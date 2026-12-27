"""ReturnToGame：回到游戏，从 HOME 菜单、确认框或者游戏里出发，最后停在游戏里。"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from control_switch.clients import (
    GameNotRunningError,
    RunFile,
    ScreenMismatchError,
    Switch,
    WaitTimeoutError,
)
from control_switch.config import BaseConfig
from control_switch.screens import HomeMenuGameRunning, HomeMenuGone
from control_switch.session import Session

from .flow import Flow
from .open_home import OpenHome


class ReturnToGame(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """按 HOME 到 HOME 菜单，再按 HOME 回到游戏；任何一步等超时，记日志后把 WaitTimeoutError 原样抛出去。

    它同时用来确认按键送得到：按了 HOME 画面不变，就报按键没送到。
    不管现在在游戏里、HOME 菜单还是切换用户前关闭软件的确认框，按 HOME 都会到 HOME 菜单，或者从 HOME 菜单回到游戏。
    到了 HOME 菜单先看有没有正在运行的游戏：没有就抛 GameNotRunningError，不再按键。
    后面的步骤都从游戏里开始，在 HOME 菜单按 B 回不了游戏。
    """

    def run(self) -> None:
        logging.info("检查按键：按 HOME")
        with self._button_check("进 HOME 菜单"):
            OpenHome(self._sw, self._switch).run()
        try:
            self.detect(HomeMenuGameRunning(), required=True)
        except ScreenMismatchError as error:
            raise GameNotRunningError("没有打开游戏，先打开游戏再跑") from error
        with self._button_check("回游戏"):
            self.press_until(lambda: self._switch.controller.click("HOME", 0), HomeMenuGone())
        # 离开 HOME 菜单之后还有一段过渡，游戏画面是放大的，认不出是什么画面。
        # 实测从按 HOME 到游戏画面不再变：lite 0.61 秒，living 0.68 秒；离开 HOME 菜单在 0.33、0.48 秒
        self._sw.pause(1.0)
        logging.info("按键检查通过")

    @staticmethod
    @contextmanager
    def _button_check(which: str) -> Iterator[None]:
        """里面等画面超时，就是按键没起作用：记日志，WaitTimeoutError 原样抛出去。"""
        try:
            yield
        except WaitTimeoutError:
            logging.error(
                f"按键：按 HOME {which}，画面没有变化。"
                "可能是按键没有送到，或者取图和按键接的不是同一台 Switch"
            )
            raise
