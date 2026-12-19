"""BasketQuiet：篮子前没有对话框。"""

from control_switch.games.sv.screens import DialogGone


class BasketQuiet(DialogGone):
    """篮子前连着 stable_for 秒都没有对话框（对话切换时框会闪一下）。看篮子前的画面最多 timeout 秒，超时就是认不出。"""

    description = "篮子前没有对话框"
    stable_for = 0.5
    timeout = 5.0
