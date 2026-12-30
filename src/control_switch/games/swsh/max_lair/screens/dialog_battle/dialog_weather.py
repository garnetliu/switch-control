"""DialogWeather：天气变了。"""

from collections.abc import Mapping
from typing import ClassVar

from ...types import Weather
from .dialog_battle_text import DialogBattleText


class DialogWeather(DialogBattleText):
    """说天气变了的话，例如「开始刮沙暴了！」「雨停了！」。

    这种话停得短，一张对上就算；字还没出完的那张对不上，出完了的下一张对得上。
    """

    description = "天气变了"
    # 只写不会读错的字：「日照」会读成「白照」「曰照」，「冰雹」会读成「冰電」
    WEATHERS: ClassVar[Mapping[str, Weather | None]] = {
        "照复原": None,
        "雨停": None,
        "沙暴停止": None,
        "不下": None,
        "照变强": "sunlight",
        "开始下雨": "rain",
        "开始刮沙暴": "sandstorm",
        "开始下冰": "hail",
    }

    def weather(self) -> Weather | None:
        """天气变成了什么，没有天气了是 None。"""
        word = self._word(self.text())
        assert word is not None
        return self.WEATHERS[word]

    def _is_wanted(self, text: str) -> bool:
        return self._word(text) is not None

    def _word(self, text: str) -> str | None:
        """text 里有 WEATHERS 里的哪一个，都没有返回 None。"""
        return next((word for word in self.WEATHERS if word in text), None)
