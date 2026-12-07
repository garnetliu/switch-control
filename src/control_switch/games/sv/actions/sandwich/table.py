"""桌子前：打开桌子的菜单、进食谱列表，桌子前有宝可梦挡着时吹口哨让开。"""

import logging
import time
from typing import Literal

from control_switch.actions import capture
from control_switch.actions.follow import Push, follow
from control_switch.games.sv import verify as sv_verify
from control_switch.games.sv.session import SvSession
from control_switch.verify import ImageChecker

from .recipes import selected_recipe_cell

SandwichState = Literal["picnic", "menu", "recipes", "dialog", "unknown"]


def is_table_menu_arrow(image: ImageChecker, sw: SvSession) -> bool:
    """桌子的菜单（做料理、更改配置……）里，选中第一项「做料理」的箭头。"""
    return sv_verify.gradient_arrow(
        image, ((0.7161, 0.3213), (0.7625, 0.4139)), sw.config, "桌子菜单箭头"
    )


def sandwich_state(sw: SvSession) -> SandwichState:
    """看桌子前现在是什么画面，最多看 30 秒：回到了野餐、桌子菜单、食谱列表、对话，或者认不出。"""
    config = sw.config
    deadline = time.monotonic() + 30.0
    while True:
        image = capture(sw, "桌子前")
        if sv_verify.is_picnic(image, config):
            return "picnic"
        if is_table_menu_arrow(image, sw):
            return "menu"
        if selected_recipe_cell(image, sw) != -1:
            return "recipes"
        if sv_verify.is_dialog(image, config):
            return "dialog"
        if time.monotonic() >= deadline:
            return "unknown"
        time.sleep(config.capture_interval)


def enter_recipe_list(sw: SvSession) -> bool:
    """在桌子前打开食谱列表，打开了返回 True；选了「做料理」之后出了对话（没有材料）返回 False。

    按 A 之后等 0.8 秒；最多 60 秒。
    """
    logging.info("在桌子前打开食谱列表")
    sw.controller.click("A", 0.8)
    start = time.monotonic()
    opened_menu = False
    while True:
        if time.monotonic() - start > 60.0:
            raise TimeoutError("60 秒了还是没打开食谱列表")
        state = sandwich_state(sw)
        if state == "picnic":
            logging.info("回到了野餐的画面，第一下 A 可能被吞了，往前走一点再按 A")
            follow(sw, (Push(0.0, 1.0, 0.8, 0.32),))
            sw.controller.click("A", 0.8)
        elif state == "menu":
            logging.info("看到「做料理」的选择箭头，按 A 进食谱列表")
            opened_menu = True
            sw.controller.click("A", 0.8)
        elif state == "recipes":
            logging.info("看到食谱列表")
            # 等列表画完
            time.sleep(1.0)
            return True
        elif state == "dialog":
            if opened_menu:
                logging.warning("选了「做料理」之后出了对话，没有材料")
                return False
            sw.controller.click("A", 0.8)
        else:
            raise RuntimeError("30 秒了还是认不出桌子前是什么画面，进不了食谱列表")


def has_a_hint(image: ImageChecker) -> bool:
    """野餐时左边有 A 按钮的提示（「聊天」）：身边有宝可梦在跟前。白色像素占比超过 0.05。"""
    return (
        image.color_ratio(
            ((0.020, 0.590), (0.055, 0.650)), (0, 0, 200), (180, 40, 255), label="A 键提示"
        )
        > 0.05
    )


def clear_mons_in_front(sw: SvSession) -> None:
    """桌子前、篮子前有宝可梦挡着时（左边出现 A 的提示），吹口哨等它们让开：每 30 秒吹一次，最多 40 次。"""
    for _ in range(40):
        deadline = time.monotonic() + 30.0
        while True:
            if not has_a_hint(capture(sw, "前面有没有宝可梦挡着")):
                return
            if time.monotonic() >= deadline:
                break
            time.sleep(sw.config.capture_interval)
        logging.info("有宝可梦挡在前面，吹口哨等 30 秒")
        sw.controller.click("R", 0)
    raise TimeoutError("20 分钟了，前面的宝可梦还是没让开")
