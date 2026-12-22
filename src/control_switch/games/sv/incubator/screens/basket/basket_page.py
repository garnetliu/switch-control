"""BasketPage：篮子前对话里，要按键时认的那几句的共同设置。"""

from control_switch.games.sv.screens import DialogText


class BasketPage(DialogText):
    """按 A 往下翻对话，等到下一句要处理的话为止，过了 interval 秒还没到就再按。

    实测按 A 后 0.24～0.26 秒出下一页的第一个字，约 0.4 秒整句出完。
    """

    interval = 0.4
