"""DialogSwapTaken：有人换成了刚抓到的。"""

from control_switch.games.swsh.screens import DialogBlackNarrow


class DialogSwapTaken(DialogBlackNarrow):
    """「梨诺决定带走飞腿郎了！」，自己换的也是这一句。"""

    description = "有人换成了刚抓到的"
    interval = 1.0
    TEXTS = ("决定带走",)
