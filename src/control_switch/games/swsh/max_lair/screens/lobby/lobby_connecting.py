"""LobbyConnecting：选了「大家一起挑战！」，正在等别人加入。"""

from control_switch.games.swsh.screens import DialogBlackNarrow

from .lobby import Lobby


class LobbyConnecting(DialogBlackNarrow, Lobby):
    """「正在等待连接……」。房主的画面是它，房间就开好了，别的机器可以进。"""

    description = "正在等待连接"
    TEXTS = ("正在等待连接",)
