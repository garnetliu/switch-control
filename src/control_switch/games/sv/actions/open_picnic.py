"""在野外开野餐，等到认出野餐的画面（丢精灵球的动画放完）为止。"""

import logging
import time

from control_switch.actions import capture, press_until, wait_until
from control_switch.games.sv import verify
from control_switch.games.sv.config import SvConfig
from control_switch.games.sv.session import SvSession
from control_switch.verify import ImageChecker

from .main_menu_open import main_menu_open
from .main_menu_to_row import main_menu_to_row


def open_picnic(sw: SvSession) -> None:
    """在野外开野餐，等到认出野餐的画面（丢精灵球的动画放完）为止，整个过程最多 120 秒。

    状态：野外按 X 开菜单；菜单里把光标移到「野餐」按 A。
    """
    config = sw.config
    logging.info("开野餐")
    # 开野餐一共最多等几秒（里面等「野餐的画面」的时间也算在内）
    timeout = 120.0
    deadline = time.monotonic() + timeout
    while True:
        image = capture(sw, "开野餐")
        if verify.is_picnic(image, config):
            break
        if verify.is_overworld(image, config):
            main_menu_open(sw)
        elif verify.is_main_menu(image, config):
            # 主菜单里「野餐」是第 2 行（从 0 数）
            main_menu_to_row(sw, 2)
            # 进野餐的动画里画面还像野外，不能再按 X，等野餐的画面出来；
            # 骑着坐骑时会弹「骑着坐骑宝可梦时无法野餐！」
            try:
                image = wait_until(
                    sw,
                    lambda s: verify.is_picnic(s, config) or _riding_dialog(s, config),
                    "野餐的画面",
                    timeout=max(deadline - time.monotonic(), 0.0),
                )
            except TimeoutError as error:
                raise TimeoutError(f"等了 {timeout} 秒，还是没开成野餐") from error
            if verify.is_picnic(image, config):
                break
            logging.info("骑着坐骑开不了野餐，关掉对话、下坐骑再开")
            press_until(
                sw,
                lambda: sw.controller.click("A", 0),
                lambda s: not verify.has_dialog_box(s, config),
                "关掉无法野餐的对话",
                interval=1,
            )
            # 下坐骑的动画大约 0.8 秒
            sw.controller.click("PLUS", 0.8)
        else:
            time.sleep(config.capture_interval)
        if time.monotonic() >= deadline:
            raise TimeoutError(f"等了 {timeout} 秒，还是没开成野餐")
    capture(sw, "野餐")


def _riding_dialog(image: ImageChecker, config: SvConfig) -> bool:
    """对话框里是「骑着坐骑宝可梦时无法野餐！」。"""
    return verify.has_dialog_box(image, config) and "无法野餐" in image.read_text(
        ((0.28, 0.75), (0.72, 0.81)), label="骑坐骑提示"
    )
