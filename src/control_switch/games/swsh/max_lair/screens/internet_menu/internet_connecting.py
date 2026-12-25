"""InternetConnecting：Y 通信正在连接互联网。"""

from control_switch.games.swsh.screens import DialogBlackNarrow

from .internet_menu import InternetMenu


class InternetConnecting(DialogBlackNarrow, InternetMenu):
    """Y 通信下面的对话框写着「正在连接……」。"""

    description = "正在连接互联网"
    TEXTS = ("正在连接",)
