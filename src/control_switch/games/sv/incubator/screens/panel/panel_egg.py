"""PanelEgg：光标在蛋上时的面板。"""

from control_switch.clients import Screenshot

from .panel import Panel


class PanelEgg(Panel):
    """名字是「蛋」，下面什么都没有，按加号也不换页。"""

    description = "蛋的面板"

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._name(screenshot).startswith("蛋")
