"""启动时的检查：确认按键真的送到了画面上的这台 Switch。"""

import logging
import time

from control_switch.device import DeviceCheckError
from control_switch.session import Session

from .capture import capture
from .restart import home_shown


def check_controller_reaches_screen(sw: Session) -> None:
    """按一下 HOME，画面变了再按一下，画面回到原来的状态；任何一步等超时抛 DeviceCheckError。

    启动时在 HOME 菜单就再按一次 HOME 回到游戏，后面的步骤都从游戏里开始，在 HOME 菜单按 B 回不了游戏。
    """
    was_home = home_shown(sw, capture(sw, "按键检查：现在是不是 HOME 菜单"))
    logging.info("检查按键：按 HOME")
    _press_and_wait(sw, not was_home, "第一次")
    _press_and_wait(sw, was_home, "第二次")
    if was_home:
        _press_and_wait(sw, False, "第三次")
    logging.info("按键检查通过")


def _press_and_wait(sw: Session, want_home: bool, which: str) -> None:
    """按 HOME，等画面变成 want_home 并且保持 1 秒。

    切换时画面有一段渐变，游戏和 HOME 菜单叠在一起，中间的帧会认成另一边；
    只看一帧就算变了，下一次 HOME 会按在动画里被吞掉（真机上检查通过了，画面却停在 HOME 菜单），
    所以要保持一段时间才算切换完。
    """
    # 画面要保持几秒才算切换完，渐变动画大约半秒
    hold = 1.0
    sw.click("HOME", 0)
    deadline = time.monotonic() + sw.config.check.timeout
    since: float | None = None
    while True:
        now = time.monotonic()
        if home_shown(sw, capture(sw, f"按键检查：{which}按 HOME 后画面变化")) == want_home:
            if since is None:
                since = now
            if now - since >= hold:
                return
        else:
            since = None
        if now >= deadline:
            raise DeviceCheckError(
                f"按键：{which}按了 HOME，画面没有变化。可能是按键没有送到，或者取图和按键接的不是同一台 Switch"
            )
