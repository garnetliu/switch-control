"""PanelJudgePage：盒子画面右边面板在评定页。"""

from control_switch.clients import Screenshot

from .panel_judgements import PanelJudgements


class PanelJudgePage(PanelJudgements):
    """六项都读到判定词就是评定页，只看一张。能力页这里是数值，蛋没有评定页。"""

    description = "面板的评定页"
    # 按 PLUS 换页有一小段动画，隔 1 秒才补按，不然会多换一页
    interval = 1.0

    def _check(self, screenshot: Screenshot) -> bool:
        return self._read(screenshot) is not None
