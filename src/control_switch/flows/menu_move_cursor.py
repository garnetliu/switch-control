"""MenuMoveCursor：把菜单的箭头移到某一项。"""

from functools import partial

from control_switch.clients import FlowError, RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.screens import Menu, MenuCursorMoved, Screen
from control_switch.session import Session
from control_switch.types import Button

from .flow import Flow


class MenuMoveCursor(Flow[Session[BaseConfig, RunFile], Switch, bool]):
    """把 menu 的箭头移到第 target 项。先等菜单出来，读出箭头在第几项、菜单一共几项，
    菜单首尾相接，往近的那边按（一样近按上），每按一下都等箭头离开原来那一项，再按新的位置决定下一下。
    最多按菜单的项数那么多下，还没到抛 FlowError。

    移到了返回 True。有倒计时的菜单要给 gone，移的时候先等到它（菜单没有了）就返回 False。
    """

    def __init__(
        self,
        sw: Session[BaseConfig, RunFile],
        switch: Switch,
        menu: Menu,
        target: int,
        gone: Screen | None = None,
    ):
        super().__init__(sw, switch)
        self._menu = menu
        self._target = target
        self._gone = () if gone is None else (gone,)

    def run(self) -> bool:
        controller = self._switch.controller
        start = MenuCursorMoved(self._menu, None)
        if not self.wait_for(
            (start, lambda: True), *((gone, lambda: False) for gone in self._gone)
        ):
            return False
        current = start.cursor()
        items = self._menu.items()
        for _ in range(items):
            if current == self._target:
                return True
            button: Button = "DUP" if (current - self._target) % items <= items // 2 else "DDOWN"
            moved = MenuCursorMoved(self._menu, current)
            push = partial(controller.click, button, 0)
            if self.press_until(push, moved, *self._gone) is not moved:
                return False
            current = moved.cursor()
        if current != self._target:
            raise FlowError(
                f"{self._menu.description}的箭头按了 {items} 下，"
                f"还是没到第 {self._target} 项，现在在第 {current} 项",
                self._grab(),
            )
        return True
