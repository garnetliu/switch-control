"""ReleaseMessage：放生之后的对话。"""

from control_switch.games.sv.screens import DialogText


class ReleaseMessage(DialogText):
    """放生之后的对话框，第二行「再见，……！」。"""

    description = "放生之后的对话「再见」"
    interval = 1.0
    LINE = DialogText.SECOND_LINE
    # 第二行：这个位置会出现的字，遇到新的直接加进来
    TEXTS = ("再见",)
