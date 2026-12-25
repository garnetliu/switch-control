"""ScientistMenuGone：回答完研究员了。"""

from control_switch.clients import Screenshot

from .scientist_menu import ScientistMenu


class ScientistMenuGone(ScientistMenu):
    """研究员没在问换不换。"""

    description = "回答完研究员"
    # 偶尔一张图认不出来不算
    stable_for = 0.5
    interval = 1.0

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
