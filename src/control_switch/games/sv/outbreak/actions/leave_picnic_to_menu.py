"""收起野餐、打开主菜单等身边的宝可梦生成。"""

import time

from control_switch.games.sv.actions import close_picnic, main_menu_open

from ..session import OutbreakSession


def leave_picnic_to_menu(sw: OutbreakSession) -> None:
    """收起野餐，马上打开主菜单，开着主菜单等 spawn_wait 秒，让身边的宝可梦生成完。

    不在野外站着等：站着会被野生的宝可梦撞进战斗，主菜单开着撞不上来。
    """
    close_picnic(sw)
    main_menu_open(sw)
    time.sleep(sw.config.spawn_wait)
