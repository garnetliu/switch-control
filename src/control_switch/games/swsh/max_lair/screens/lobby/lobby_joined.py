"""LobbyJoined：和别的机器进了同一个房间。"""

from .lobby_menu import LobbyMenu


class LobbyJoined(LobbyMenu):
    """菜单是「准备就绪！ / 退出」，还没按。"""

    description = "进了房间，可以准备"
    FIRST_ITEM = "准备就绪"
    # 房间开着的时间，一共 3 分钟
    timeout = 200.0
