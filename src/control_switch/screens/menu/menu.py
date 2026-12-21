"""Menu：只能上下移箭头的菜单。"""

from abc import abstractmethod

from control_switch.clients import Screenshot

from ..screen import Screen


class Menu(Screen):
    """只能上下移箭头的菜单，最多 ITEMS 项，从上往下数第 0 项开始；首尾相接，最上面再按上到最下面。

    每一项在画面上的位置和怎么认箭头写在子类的 _selected 里，_check 也由子类写。
    """

    # 一共几项
    ITEMS: int

    @abstractmethod
    def _selected(self, screenshot: Screenshot) -> int | None:
        """箭头在第几项，找不到是 None。"""

    def items(self) -> int:
        """认出这个菜单的那张图上一共几项。默认是 ITEMS，项数会变的菜单在子类里改。"""
        return self.ITEMS

    def cursor(self) -> int:
        """认出这个菜单的那张图上箭头在第几项。认出来时找不到箭头是子类的 _check 写错了，抛 RuntimeError。"""
        selected = self._selected(self.screenshot)
        if selected is None:
            raise RuntimeError(f"认出了{self.description}，却找不到箭头")
        return selected
