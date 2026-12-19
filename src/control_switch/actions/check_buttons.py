"""启动时的检查：确认按键真的送到了画面上的这台 Switch。"""

import logging

from control_switch.device import DeviceCheckError
from control_switch.session import Session
from control_switch.verify.system import HOME_HINT, home_shown

from .capture import capture
from .press_until_changed import press_until_changed
from .wait_until import wait_until


def check_buttons(sw: Session) -> None:
    """按 HOME 看画面有没有跟着变，最后停在游戏里；任何一步等超时抛 DeviceCheckError。

    在游戏里：按 HOME 到 HOME 菜单，再按 HOME 回游戏。在 HOME 菜单：按 HOME 回游戏。
    后面的步骤都从游戏里开始，在 HOME 菜单按 B 回不了游戏。
    """
    was_home = home_shown(capture(sw, "按键检查：现在是不是 HOME 菜单"))
    logging.info("检查按键：按 HOME")
    if not was_home:
        _press_and_wait(sw, True, "进 HOME 菜单")
    _press_and_wait(sw, False, "回游戏")
    logging.info("按键检查通过")


def _press_and_wait(sw: Session, want_home: bool, which: str) -> None:
    """按 HOME，直到 HOME 提示那块画面变了（没变就补按），再等画面到 want_home 那一边。"""
    # 按 HOME 生效后，最多等几秒画面到 HOME 菜单或者离开 HOME 菜单
    timeout = 10.0
    what = f"按键检查：按 HOME {which}"
    try:
        press_until_changed(
            sw, lambda: sw.controller.click("HOME", 0), HOME_HINT, what, interval=2.0
        )
        wait_until(
            sw,
            lambda image: home_shown(image) == want_home,
            what,
            timeout=timeout,
        )
    except TimeoutError as error:
        raise DeviceCheckError(
            f"按键：按 HOME {which}，画面没有变化。可能是按键没有送到，或者取图和按键接的不是同一台 Switch"
        ) from error
