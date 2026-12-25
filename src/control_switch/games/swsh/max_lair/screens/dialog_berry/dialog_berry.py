"""DialogBerry：路上的树果。"""

from control_switch.games.swsh.screens import DialogBlackNarrow


class DialogBerry(DialogBlackNarrow):
    """「有树果掉在地上！」和「宝可梦吃了掉在地上的树果后，」两句都算。"""

    description = "路上的树果"
    TEXTS = ("掉在地上",)
