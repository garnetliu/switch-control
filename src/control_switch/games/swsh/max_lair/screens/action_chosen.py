"""ActionChosen：这一回合选好了要做什么。"""

from control_switch.games.swsh.screens import DialogBlackAll


class ActionChosen(DialogBlackAll):
    """下面出现了战斗里的对话框：选好了，或者倒计时到了游戏自己选的。

    「无法使出」也是这种对话框，选招式时要和 DialogMoveBlocked 一起等。
    """

    description = "这一回合选好了"
    # 对话框刚出来时有一会儿没有字，看不出是不是「无法使出」
    stable_for = 0.5
    # 要等全部人选好；有人极巨化时，截图上隔 24 秒才出现对话框
    timeout = 180.0
    interval = 2.0
