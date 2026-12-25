"""MainMenuMoveCursor：主菜单里把光标移到某一项。"""

from functools import partial

from control_switch.clients import FlowError, RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session
from control_switch.types import Button

from ..screens import MainMenu, MainMenuCursorMoved
from ..types import MainMenuCursor


class MainMenuMoveCursor(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """把主菜单的光标移到 target。要在主菜单里开始。

    每按一下方向键都看光标动了没有，没动就再按，动了按新的位置决定下一下按什么：
    不在 target 那一边就按左右过去；在同一边就上下走，一列 ROWS 格首尾相接，往近的那边按。
    最多按 MAX_PRESSES 下，还没到抛 FlowError。
    """

    # 一列几格（左边队伍 6 格加坐骑，右边 6 行加「付费新增内容」）
    ROWS = 7
    # 换一次边，再走半列
    MAX_PRESSES = 1 + ROWS // 2 + 1

    def __init__(self, sw: Session[BaseConfig, RunFile], switch: Switch, target: MainMenuCursor):
        super().__init__(sw, switch)
        self._target = target

    def run(self) -> None:
        controller = self._switch.controller
        current = self.detect(MainMenu(), required=True).cursor()
        for _ in range(self.MAX_PRESSES):
            if current == self._target:
                return
            button = self._next_button(current)
            current = self.press_until(
                partial(controller.click, button, 0), MainMenuCursorMoved(current)
            ).cursor()
        if current != self._target:
            raise FlowError(
                f"光标按了 {self.MAX_PRESSES} 下，还是没到 {self._target}，现在在 {current}",
                self._grab(),
            )

    def _next_button(self, current: MainMenuCursor) -> Button:
        """从 current 往 target 下一下该按哪个方向键。"""
        if current.side != self._target.side:
            return "DRIGHT" if self._target.side == "right" else "DLEFT"
        return "DUP" if (current.row - self._target.row) % self.ROWS <= self.ROWS // 2 else "DDOWN"
