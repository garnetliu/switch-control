"""Menu：只能上下移箭头的菜单。"""

from abc import abstractmethod
from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.types import Rect

from ...screen import Screen


class Menu(Screen):
    """只能上下移箭头的菜单，最多 ITEMS 项，从上往下数第 0 项开始；首尾相接，最上面再按上到最下面。

    选中的那一项左边有个尖朝右的箭头，在每一项的框里比箭头的模板。每一项的框由子类的 _arrow_areas 给，_check 也由子类写。
    """

    # 一共几项
    ITEMS: int
    # 空心的三角箭头，透明的地方不比
    ARROW = Template(Path(__file__).with_name("menu_arrow.png"))
    # 选中的那一项 0.98～0.995，别的位置和别的画面最高 0.919
    ARROW_MIN_SCORE = 0.96
    # 按一下方向键之后最多看几秒，箭头还没动就再按（MenuMoveCursor 用）。要比箭头移一格的时间长，不然会多移一格。
    # 和 interval 是两回事：interval 是等这个菜单出来时多久补按。
    # 按日志算的：选首发移一格平均 lite 0.48 秒、living 0.25 秒；0.5 秒在选首领的菜单上多移过一格
    move_interval = 0.8

    @abstractmethod
    def _arrow_areas(self) -> tuple[Rect, ...]:
        """每一项找箭头的框，从第 0 项开始。相邻两项的框可以重叠，但是不能装下另一项的整个箭头。"""

    def _selected(self, screenshot: Screenshot) -> int | None:
        """箭头在第几项：取最像并且达到 ARROW_MIN_SCORE 的那一项，找不到是 None。"""
        scores = [
            screenshot.similarity(area, self.ARROW, label=f"{self.description}的箭头")
            for area in self._arrow_areas()
        ]
        best = max(scores)
        return scores.index(best) if best >= self.ARROW_MIN_SCORE else None

    def items(self) -> int:
        """认出这个菜单的那张图上一共几项。默认是 ITEMS，项数会变的菜单在子类里改。"""
        return self.ITEMS

    def cursor(self) -> int:
        """认出这个菜单的那张图上箭头在第几项。认出来时找不到箭头是子类的 _check 写错了，抛 RuntimeError。"""
        selected = self._selected(self.screenshot)
        if selected is None:
            raise RuntimeError(f"认出了{self.description}，却找不到箭头")
        return selected
