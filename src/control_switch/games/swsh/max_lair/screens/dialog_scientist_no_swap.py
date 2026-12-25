"""DialogScientistNoSwap：路上的研究员说没有人换。"""

from control_switch.games.swsh.screens import DialogWhite


class DialogScientistNoSwap(DialogWhite):
    """「没人希望交换啊。」"""

    description = "研究员说没有人换"
    TEXT_AREAS = (((262 / 1280, 585 / 720), (1020 / 1280, 638 / 720)),)
    TEXTS = ("没人希望交换",)
