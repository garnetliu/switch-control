"""ReturnToGame：回到游戏，从 HOME 菜单、确认框或者游戏里出发，最后停在游戏里。"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from control_switch.clients import GameNotRunningError, ScreenMismatchError, WaitTimeoutError
from control_switch.config import BaseConfig
from control_switch.screens import (
    CloseSoftwareDialog,
    CloseSoftwareDialogGone,
    HomeMenu,
    HomeMenuGameRunning,
    HomeMenuGone,
    Screen,
)
from control_switch.session import Session

from .flow import Flow
from .open_home import OpenHome


class ReturnToGame(Flow[Session[BaseConfig], None]):
    """按 HOME 到 HOME 菜单，再按 HOME 回到游戏；任何一步等超时，记日志后把 WaitTimeoutError 原样抛出去。

    它同时用来确认按键送得到：按了 HOME 画面不变，就报按键没送到。
    不管现在在游戏里、HOME 菜单还是切换用户前关闭软件的确认框，按 HOME 都会到 HOME 菜单，或者从 HOME 菜单回到游戏。
    到了 HOME 菜单先看有没有正在运行的游戏：没有就抛 GameNotRunningError，不再按键。
    后面的步骤都从游戏里开始，在 HOME 菜单按 B 回不了游戏。
    """

    def run(self) -> None:
        logging.info("检查按键：按 HOME")
        # 看一眼现在停在哪：是确认框，还是别的（HOME 菜单或者游戏里，OpenHome 自己分）
        if self._sw.detect(self._device, CloseSoftwareDialog()) is not None:
            with self._button_check("关掉确认框"):
                self._press_home_until(CloseSoftwareDialogGone())
            # 确认框淡出的那几帧既不是确认框也不是 HOME 菜单，等 HOME 菜单出来
            self._sw.wait_for(self._device, HomeMenu())
        else:
            with self._button_check("进 HOME 菜单"):
                OpenHome(self._sw, self._device).run()
        try:
            self._sw.detect(self._device, HomeMenuGameRunning(), required=True)
        except ScreenMismatchError as error:
            raise GameNotRunningError("没有打开游戏，先打开游戏再跑") from error
        with self._button_check("回游戏"):
            self._press_home_until(HomeMenuGone())
        logging.info("按键检查通过")

    def _press_home_until(self, screen: Screen) -> None:
        """按 HOME，直到等到 screen。补按间隔和超时见 screen。"""
        self._sw.press_until(
            self._device,
            lambda: self._device.controller.click("HOME", 0),
            screen,
        )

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
