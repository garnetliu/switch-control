"""DialogFaintedGone：倒下的那句话走了。"""

from control_switch.clients import Screenshot

from .dialog_fainted import DialogFainted


class DialogFaintedGone(DialogFainted):
    """画面上不再是 names 里这只倒下的那句话。记完一次倒下等它，同一句不会记两次。"""

    description = "倒下的那句话走了"
    # 偶尔一张图认不出来不算
    stable_count = 3

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
