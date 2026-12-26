"""DialogSwapNone：没有人换成刚抓到的。"""

from control_switch.games.swsh.screens import DialogBlackNarrow


class DialogSwapNone(DialogBlackNarrow):
    """「决定和现在的宝可梦们 / 一起继续前进了！」"""

    description = "没有人换成刚抓到的"
    interval = 1.0
    TEXTS = ("决定和现在的",)
