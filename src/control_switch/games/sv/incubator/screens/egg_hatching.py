"""EggHatching：转圈时蛋要孵出来了。"""

from control_switch.games.sv.screens import Dialog


class EggHatching(Dialog):
    """蛋要孵出来时画面停住，弹出「咦？」的对话框。一个蛋最多转 timeout 秒。"""

    description = "孵化的对话"
    timeout = 600.0
