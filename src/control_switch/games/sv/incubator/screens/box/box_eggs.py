"""BoxEggs：盒子画面上盒子里和队伍里的蛋。"""

from functools import cache
from pathlib import Path

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen

from ...config import IncubatorConfig
from ...types import Eggs


class BoxEggs(ValueScreen[Eggs]):
    """value 是盒子里哪些格子是蛋、队伍里有几个蛋。光标停着的格子里的蛋会被压扁比不出来，光标要先移到格子外面。

    盒子：每一格里找蛋的模板，超过 MIN_SCORE 的是蛋。队伍：每一行的名字是「蛋」就算一个。
    """

    description = "盒子和队伍里的蛋"
    EGG = Path(__file__).with_name("egg.png")
    MIN_SCORE = 0.9

    @staticmethod
    @cache
    def _egg(path: Path) -> Screenshot:
        return Screenshot(path.read_bytes())

    def _read(self, screenshot: Screenshot) -> Eggs:
        config = IncubatorConfig
        egg = self._egg(self.EGG)
        slots: list[tuple[int, int]] = []
        for row in range(config.box_rows):
            for col in range(config.box_columns):
                # 第 0 行第 0 列的格子，相邻两格横向隔 0.0656、纵向隔 0.1167
                left, top = 0.234 + 0.0656 * col, 0.183 + 0.1167 * row
                cell = ((left, top), (left + 0.0625, top + 0.111))
                if screenshot.template_score(cell, egg, label="盒子里的蛋") > self.MIN_SCORE:
                    slots.append((row, col))
        # 队伍第 0 行名字的位置，每往下一行加 0.1167
        party = sum(
            screenshot.read_text(
                ((0.03, 0.235 + 0.1167 * row), (0.17, 0.29 + 0.1167 * row)), label="队伍里的蛋"
            ).startswith("蛋")
            for row in range(config.party_rows)
        )
        return Eggs(tuple(slots), party)
