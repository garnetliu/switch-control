"""DialogSwapNone：没有人换成刚抓到的。"""

from control_switch.games.swsh.screens import DialogBlackNarrow


class DialogSwapNone(DialogBlackNarrow):
    """「决定和现在的宝可梦们 / 一起继续前进了！」"""

    description = "没有人换成刚抓到的"
    # 按了键之后平均 2.7 秒才出来，间隔改成 0.5 秒也是一样久
    interval = 1.0
    TEXTS = ("决定和现在的",)
