"""sandwich：开野餐，用自由模式做一个带闪耀力的三明治吃掉，收起野餐。"""

import logging
import time

from control_switch.actions.follow import Push, follow
from control_switch.games.sv.actions import open_picnic
from control_switch.games.sv.actions.sandwich import (
    clear_mons_in_front,
    enter_recipe_list,
    make_free_sandwich,
)

from ..actions import leave_picnic_to_menu, load_sandwich
from ..session import OutbreakSession


def sandwich(sw: OutbreakSession) -> str:
    """做 config 里指定的三明治吃掉。开收了一次野餐，身边的宝可梦也跟着重新生成，接着去读。"""
    config = sw.config
    if not config.sandwich_power:
        return "scan"
    sw.frames.clear()
    recipe = load_sandwich(config.sandwich_power, config.sandwich_type)
    logging.info(f"做三明治：{recipe.filling}，{'、'.join(recipe.condiments)}")
    # 桌子摆在人面前，镜头不在身后时往前推走不到桌子；刚回到野外时按键会被吞掉，先等 1 秒
    time.sleep(1.0)
    sw.controller.click("L", 0.72)
    open_picnic(sw)
    # 开了野餐，往前走到桌子前
    follow(sw, (Push(0.0, 1.0, 0.24, 0.32),))
    clear_mons_in_front(sw)
    if not enter_recipe_list(sw):
        raise RuntimeError(
            "桌子前选了「做料理」之后出了对话，进不了食谱列表：包包里没有做三明治的材料了"
            f"（要{recipe.filling}和{'、'.join(recipe.condiments)}），补上材料再跑"
        )
    powers = make_free_sandwich(sw, recipe.filling, list(recipe.condiments))
    sw.sandwich_at = time.monotonic()
    missing = [effect for effect in recipe.effects if not any(effect in line for line in powers)]
    if missing:
        logging.warning(f"吃的时候没读到这些食力：{'、'.join(missing)}；读到的是 {powers}")
    else:
        logging.info(f"得到的食力：{'；'.join(powers)}")
    leave_picnic_to_menu(sw)
    return "scan"
