"""DialogSwapTaken：有人换成了刚抓到的。"""

from control_switch.games.swsh.screens import DialogBlackNarrow


class DialogSwapTaken(DialogBlackNarrow):
    """「梨诺决定带走飞腿郎了！」，自己换的也是这一句。"""

    description = "有人换成了刚抓到的"
    # 按了键之后平均 2.7 秒才出来，间隔改成 0.5 秒也是一样久
    interval = 1.0
    TEXTS = ("决定带走",)
