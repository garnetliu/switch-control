"""BoxMoveCursor：盒子画面里把光标移到某一格。"""

import logging
from functools import partial

from control_switch.clients import FlowError
from control_switch.flows import Flow
from control_switch.types import Button

from ..clients import IncubatorSwitch
from ..screens import Box, BoxCursorMoved
from ..session import IncubatorSession
from ..types import Cursor


class BoxMoveCursor(Flow[IncubatorSession, IncubatorSwitch, None]):
    """把光标移到 target。先等光标的箭头出来，读出起点，
    每按一下方向键都看光标动了没有，没动就再按，动了按新的位置决定下一下按什么。
    最多按光标能停的位置数那么多下，还没到抛 FlowError。

    selecting：在选择模式里（按过减号正在框选）。这时光标出不了格子，从第一行往上、最后一行往下都不动，
    所以上下左右都直接朝目标走，不绕一圈。
    """

    def __init__(
        self,
        sw: IncubatorSession,
        switch: IncubatorSwitch,
        target: Cursor,
        *,
        selecting: bool = False,
    ):
        super().__init__(sw, switch)
        self._target = target
        self._selecting = selecting

    def run(self) -> None:
        config = self._sw.config
        # 上一步刚按完键（放生、放下）时箭头可能还没出来，等它出来再读起点
        start = Box()
        self.wait_for(start)
        current = start.cursor()
        # 光标能停的位置：队伍、盒子格子、盒子名和「一览」「搜寻」
        max_presses = config.party_rows + config.box_rows * config.box_columns + 3
        for _ in range(max_presses):
            if current == self._target:
                return
            button = self._next_button(current)
            moved = self.press_until(partial(self._press, button, current), BoxCursorMoved(current))
            current = moved.cursor()
        if current != self._target:
            raise FlowError(
                f"光标按了 {max_presses} 下，还是没到 {self._target}，现在在 {current}",
                self._grab(),
            )

    def _press(self, button: Button, current: Cursor) -> None:
        """按一下方向键，每按一下记一行日志：同一个位置连着几行就是补按了。"""
        logging.info(f"光标在 {current}，按 {button}")
        self._switch.controller.click(button, 0)

    @staticmethod
    def _coordinates(cursor: Cursor) -> tuple[int, int]:
        """光标位置换成 (列, 行)：盒子格子是 (列, 行 0 到 4)，队伍是列 -1，
        盒子名是 (2, -1)，「一览」是 (1, 5)，「搜寻」是 (4, 5)。上下、左右都是 7 格一循环。"""
        if cursor.place == "party":
            return -1, cursor.row
        if cursor.place == "slots":
            return cursor.col, cursor.row
        return ((2, -1), (1, 5), (4, 5))[cursor.row]

    def _next_button(self, current: Cursor) -> Button:
        """从 current 往目标下一下该按哪个方向键，照 PokemonAutomation 的 BoxDetector::move_cursor：

        在队伍里时，目标也在队伍就上下按，不然先出队伍：目标列小于 3 往右，否则往左；
        不在队伍里就先上下移到目标那一行，再左右移到目标那一列，都按 7 格循环走近的那边；选择模式里直接朝目标走。
        从盒子名、「一览」、「搜寻」出来落到哪一列会随之前光标所在的列变，所以每按一下都按实际位置重新决定。
        """
        current_x, current_y = self._coordinates(current)
        target_x, target_y = self._coordinates(self._target)
        if current_x == -1:
            if target_x == -1:
                return "DUP" if target_y < current_y else "DDOWN"
            return "DRIGHT" if target_x < 3 else "DLEFT"
        if self._selecting:
            if current_y != target_y:
                return "DUP" if target_y < current_y else "DDOWN"
            return "DLEFT" if target_x < current_x else "DRIGHT"
        if current_y != target_y:
            return "DUP" if (current_y - target_y) % 7 <= 3 else "DDOWN"
        return "DLEFT" if (current_x - target_x) % 7 <= 3 else "DRIGHT"
