"""DialogTerrain：场地变了。"""

from collections.abc import Mapping
from typing import ClassVar

from control_switch.clients import Screenshot

from ...types import Terrain
from .dialog_battle import DialogBattle


class DialogTerrain(DialogBattle):
    """说场地变了的话，例如「脚下传来了奇妙的感觉！」「脚下的电光消失不见了！」。

    这种话停得短，一张对上就算；字还没出完的那张对不上，出完了的下一张对得上。
    """

    description = "场地变了"
    # 说场地的都有「脚下」，后面写的是哪种场地；没有了也写着是哪种，先看「消失」
    TERRAIN_TEXT = "脚下"
    TERRAINS: ClassVar[Mapping[str, Terrain | None]] = {
        "消失": None,
        "电光": "electric",
        "青草": "grassy",
        "雾气": "misty",
        "奇妙": "psychic",
    }

    def terrain(self) -> Terrain | None:
        """场地变成了什么，没有场地了是 None。"""
        word = self._word(self.screenshot)
        assert word is not None
        return self.TERRAINS[word]

    def _texts_match(self, screenshot: Screenshot) -> bool:
        return self._word(screenshot) is not None

    def _word(self, screenshot: Screenshot) -> str | None:
        """写着 TERRAINS 里的哪一个，不是说场地的、都没有返回 None。"""
        text = self._read(screenshot)
        if self.TERRAIN_TEXT not in text:
            return None
        return next((word for word in self.TERRAINS if word in text), None)
