"""DialogPrompt：带「是 / 否」选择框的对话框。"""

from control_switch.clients import Screenshot

from .dialog import Dialog


class DialogPrompt(Dialog):
    """对话框上方有选择框，选择框里有选中的箭头。"""

    description = "带「是 / 否」选择框的对话框"
    timeout = 10.0
    # 按键之后选择框最多几秒出来
    interval = 1.5

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._has_choice_arrow(screenshot)
