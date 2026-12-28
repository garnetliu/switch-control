"""ReleaseConfirm：放生的确认框。"""

from control_switch.games.sv.screens import DialogPrompt


class ReleaseConfirm(DialogPrompt):
    """「真的要放生吗」的「是 / 否」选择框，不管箭头在哪一项。光标默认在「否」。"""

    description = "放生确认框"
    interval = 0.3
    # 按键之后箭头移到另一项最多几秒。实测篮子前的选择框按上、下后 0.18～0.21 秒换到另一项
    move_interval = 0.3
