"""SandwichResult：三明治吃完的结果画面。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class SandwichResult(Screen):
    """右上角列着得到的食力，第一行写着「某某力：属性」，底下是星星和三明治的名字。

    星星的个数会变，不按星星认。画面停着等按 A，按了约 1.6 秒回到野餐。
    """

    description = "三明治的结果"
    # 第一行食力的名字
    FIRST_POWER: Rect = ((0.645, 0.04), (0.76, 0.085))
    # 插好签子按 A 之后，吃的动画放约 15 秒才出来
    interval = 20.0

    def _check(self, screenshot: Screenshot) -> bool:
        return screenshot.has_text(self.FIRST_POWER, "力", label="得到的食力")
