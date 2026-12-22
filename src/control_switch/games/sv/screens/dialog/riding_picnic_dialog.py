"""RidingPicnicDialog：骑着坐骑开野餐时的对话。"""

from .dialog_text import DialogText


class RidingPicnicDialog(DialogText):
    """骑着坐骑在主菜单按「野餐」，主菜单关掉回到野外，对话框第一行是「骑着坐骑宝可梦时无法野餐！」，按 A 关掉。"""

    description = "骑着坐骑开野餐的对话"
    LINE = DialogText.FIRST_LINE
    TEXTS = ("骑着坐骑宝可梦时无法野餐",)
