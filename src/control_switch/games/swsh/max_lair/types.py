"""极巨大冒险用到的类型。"""

from enum import StrEnum


class Game(StrEnum):
    """开着的是剑还是盾，值是 HOME 菜单上的名字。"""

    SWORD = "宝可梦 剑"
    SHIELD = "宝可梦 盾"
