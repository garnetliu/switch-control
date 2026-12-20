"""BoxMoveColumn：盒子里把一整列搬到别处。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import BoxCursorAt
from ..session import IncubatorSession
from ..types import Cursor
from .box_drop import BoxDrop
from .box_hold import BoxHold
from .box_move_cursor import BoxMoveCursor


class BoxMoveColumn(Flow[IncubatorSession, IncubatorSwitch, None]):
    """光标移到一列最上面的 source，按减号、按 DDOWN 选到这一列最下面、按 A 拿起，放到 target。"""

    def __init__(
        self, sw: IncubatorSession, switch: IncubatorSwitch, source: Cursor, target: Cursor
    ):
        super().__init__(sw, switch)
        self._source = source
        self._target = target

    def run(self) -> None:
        config = self._sw.config
        controller = self._switch.controller
        source = self._source
        bottom = config.party_rows - 1 if source.place == "party" else config.box_rows - 1
        BoxMoveCursor(self._sw, self._switch, source).run()
        BoxHold(self._sw, self._switch, "MINUS").run()
        self.press_until(
            lambda: controller.click("DDOWN", 0),
            BoxCursorAt(Cursor(source.place, bottom, source.col)),
        )
        controller.click("A", 0)
        # 拿起一整列后光标会从最下面跳回这一列最上面，跳之前就读位置会按错的起点算路线
        self.wait_for(BoxCursorAt(source))
        BoxMoveCursor(self._sw, self._switch, self._target).run()
        BoxDrop(self._sw, self._switch).run()
