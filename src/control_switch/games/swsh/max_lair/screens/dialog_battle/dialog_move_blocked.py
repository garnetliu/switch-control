"""DialogMoveBlocked：选的招式用不了。"""

from .dialog_battle import DialogBattle


class DialogMoveBlocked(DialogBattle):
    """选了被封住的招式，第二行写着「而无法使出电磁飘浮！」。"""

    description = "「无法使出」"
    TEXTS = ("", "无法使出")
