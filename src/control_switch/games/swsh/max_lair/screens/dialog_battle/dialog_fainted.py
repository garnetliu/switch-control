"""DialogFainted：有宝可梦倒下，风暴变强了。"""

from collections.abc import Mapping
from typing import ClassVar

from .dialog_battle_text import DialogBattleText


class DialogFainted(DialogBattleText):
    """每倒下一只，风暴就变强一次，四句话不一样，看是哪一句就知道这一局一共倒下了几次。

    自己的、队友的都算。第四句是「夜暮林夕他们 / 被风刮到巢穴外了……」，这一局输了。
    """

    description = "风暴变强了"
    # 写着的字 → 一共倒下了几次，读错一个字也算
    COUNTS: ClassVar[Mapping[str, int]] = {
        "上空的风暴变强": 1,
        "风暴变得越来越强": 2,
        "已经快要无法抵挡风暴": 3,
        "被风刮到巢穴外": 4,
    }

    def count(self) -> int:
        """这一局整个队伍一共倒下了几次。"""
        count = self._count(self.text())
        assert count is not None
        return count

    def _is_wanted(self, text: str) -> bool:
        return self._count(text) is not None

    def _count(self, text: str) -> int | None:
        """text 说的是一共倒下了几次，不是说风暴的返回 None。"""
        return next(
            (count for word, count in self.COUNTS.items() if self._match_text(text, (word,))),
            None,
        )
