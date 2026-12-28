"""LobbyStart：刚进组队页面，还没开始组队。"""

from .lobby_menu import LobbyMenu


class LobbyStart(LobbyMenu):
    """菜单是「大家一起挑战！ / 发起单人挑战！ / 退出」。"""

    description = "刚进组队页面"
    FIRST_ITEM = "大家一起挑战"
    # 「发起单人挑战！」是第几项
    ALONE = 1
