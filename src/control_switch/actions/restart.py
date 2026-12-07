"""重启游戏。"""

import logging
import time

from control_switch.session import Session
from control_switch.verify.system import (
    close_dialog_shown,
    colorful,
    home_shown,
    user_picker_shown,
)

from .capture import capture
from .press_until import press_until
from .wait_until import wait_until


def restart(sw: Session) -> None:
    """关掉游戏再重新打开，直到开场画面变黑并停止按键。"""
    restart_to_title(sw)
    enter_game(sw)
    logging.info("游戏已重启")


def restart_to_title(sw: Session) -> None:
    """关掉游戏再重新打开，等到开场的彩色画面出现为止，不按键进游戏。

    做法：HOME 菜单上按 Y 切换用户，要先关掉正在运行的软件，确认框默认选中「关闭」，按 A；
    关掉之后出现选用户的界面，按 A 用默认选中的用户，游戏就直接重新启动了。
    """
    # 关掉软件后等选用户的界面最多几秒，选了用户后等开场的彩色画面最多几秒
    load_timeout, boot_timeout = 30.0, 60.0
    # 已经在 HOME 上就不能再按 HOME：HOME 上按 HOME 是回到游戏（真机上因此重启失败过）
    if not home_shown(capture(sw, "是不是在 HOME 菜单")):
        sw.controller.click("HOME", 0)
        wait_until(sw, home_shown, "HOME 菜单")
    # HOME 菜单刚出来时按的 Y 会被吞掉（真机上出现过，画面停在 HOME），所以一直按到确认框出来
    press_until(
        sw, lambda: sw.controller.click("Y", 0), close_dialog_shown, "切换用户前关闭软件的确认框"
    )
    sw.controller.click("A", 0)
    wait_until(sw, user_picker_shown, "选用户的界面", timeout=load_timeout)
    sw.controller.click("A", 0)
    logging.info("游戏已关闭，重新启动")
    wait_until(sw, colorful, "开场的彩色画面", timeout=boot_timeout)


def enter_game(sw: Session) -> None:
    """开场彩色画面出现之后用：持续按 A，每次截图检查，画面变黑就停止。超过 timeout 秒还没变黑抛 TimeoutError。"""
    screen = capture(sw, "进游戏")
    presses = 0
    deadline = time.monotonic() + sw.config.wait_timeout
    while not screen.is_black():
        if time.monotonic() >= deadline:
            raise TimeoutError(f"等了 {sw.config.wait_timeout} 秒，画面一直没有变黑：进游戏")
        sw.controller.click("A", 0)
        presses += 1
        screen = capture(sw, "进游戏")
    logging.info(f"画面变黑，停止按 A（共按 {presses} 次）")
