"""DialogFainted：有一只倒下了。"""

from collections.abc import Sequence

from control_switch.clients import Screenshot

from .dialog_battle import DialogBattle


class DialogFainted(DialogBattle):
    """「凛香的直冲熊倒下了！」，自己的、队友的都是。

    这句话停得很短：真机上隔 0.3 秒截一张，只有一张上有它，所以一张对上就算。

    看第一行里有没有「的＋名字＋倒下」，名字是 names 里的，读错一个字也算。
    前面训练家的名字、后面的「了！」不比，字还没出完也认得出。
    names 是空的（队伍里有不知道是哪只的）时比不出来，只看第一行有没有「倒下」两个字。
    """

    description = "有一只倒下了"
    TEXT = "倒下"

    def __init__(self, names: Sequence[str] = ()):
        """names：队伍里的宝可梦，游戏里写的名字。"""
        self._choices = {f"的{name}{self.TEXT}": name for name in names}

    def name(self) -> str:
        """倒下的是哪只，names 是空的时不知道，返回空的。"""
        return self._fainted(self.screenshot) or ""

    def _texts_match(self, screenshot: Screenshot) -> bool:
        return self._fainted(screenshot) is not None

    def _fainted(self, screenshot: Screenshot) -> str | None:
        """倒下的是哪只；写的不是倒下返回 None；names 是空的、写的是倒下返回空的。"""
        area = self.TEXT_AREAS[0]
        if not self._choices:
            text = screenshot.read_text(area, label=self.description)
            return "" if self.TEXT in text else None
        found = screenshot.read_choice(
            area, tuple(self._choices), label=self.description, part=True
        )
        return None if found is None else self._choices[found]
