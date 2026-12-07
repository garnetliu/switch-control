"""战斗画面上的菜单现在是哪一个：战斗菜单（第一项「战斗」，自己倒下时是「助威」）、招式列表。

步骤（steps/battle.py）和看画面读数据（screen_battle.py）都用这里的判断，只写这一份。
"""

from control_switch.verify import ImageChecker

from .session import LairSession


def fight_menu_shown(sw: LairSession, image: ImageChecker) -> bool:
    """战斗菜单在，第一项是「战斗」。"""
    return image.has_text(sw.config.rects.battle_menu_text, "战斗", label="战斗菜单「战斗」")


def cheer_menu_shown(sw: LairSession, image: ImageChecker) -> bool:
    """战斗菜单在，自己倒下了，第一项是「助威」。"""
    return image.has_text(sw.config.rects.battle_menu_text, "助威", label="战斗菜单「助威」")


def battle_menu_shown(sw: LairSession, image: ImageChecker) -> bool:
    """战斗菜单在，不管第一项是「战斗」还是「助威」。"""
    return fight_menu_shown(sw, image) or cheer_menu_shown(sw, image)


def move_list_shown(sw: LairSession, image: ImageChecker) -> bool:
    """招式列表在：正上方有「招式说明」（战斗菜单上同一个位置是「信息」，选目标界面上没有字）。"""
    return image.has_text(sw.config.rects.move_hint, "招式说明", label="招式列表")
