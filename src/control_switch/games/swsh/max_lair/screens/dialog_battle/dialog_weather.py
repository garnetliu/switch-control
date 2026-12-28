"""DialogWeather：天气变了。"""

from collections.abc import Mapping
from typing import ClassVar

from control_switch.clients import Screenshot

from ...types import Weather
from .dialog_battle import DialogBattle


class DialogWeather(DialogBattle):
    """说天气变了的话，例如「开始刮沙暴了！」「雨停了！」。

    这种话停得短，一张对上就算；字还没出完的那张对不上，出完了的下一张对得上。
    """

    description = "天气变了"
    # 只写不会读错的字：「日照」会读成「白照」「曰照」，「冰雹」会读成「冰電」
    WEATHERS: ClassVar[Mapping[str, Weather | None]] = {
        "照复原": None,
        "雨停": None,
        "沙暴停止": None,
        "不下了": None,
        "照变强": "sunlight",
        "开始下雨": "rain",
        "开始刮沙暴": "sandstorm",
        "开始下冰": "hail",
    }

    def weather(self) -> Weather | None:
        """天气变成了什么，没有天气了是 None。"""
        word = self._word(self.screenshot)
        assert word is not None
        return self.WEATHERS[word]

    def _texts_match(self, screenshot: Screenshot) -> bool:
        return self._word(screenshot) is not None

    def _word(self, screenshot: Screenshot) -> str | None:
        """写着 WEATHERS 里的哪一个，都没有返回 None。"""
        text = self._read(screenshot)
        return next((word for word in self.WEATHERS if word in text), None)
