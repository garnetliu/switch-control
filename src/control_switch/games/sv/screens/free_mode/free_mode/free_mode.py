"""FreeMode：做料理的自由模式，自己挑馅料、调味料、签子。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect


class FreeMode(Screen):
    """左上角是篮子图标和「自由模式」，右上角「自由发挥吧！」左边是绿色的刀叉圆形图标。

    两个图标是背景透明的模板，只比图标本身：后面的底色跟着野餐的桌布变。
    食谱模式左上角的篮子图标一样，文字是「食谱模式」，右上角是别的图标。
    左边的列表是馅料、调味料、签子里的哪一个，由子类用 _list_is 再认。
    """

    description = "自由模式"
    # 两个图标，每边比图标放宽 6 像素找（720p）
    TITLE_ICON = Template(Path(__file__).with_name("title_icon.png"))
    TITLE_ICON_AREA: Rect = ((18 / 1280, 3 / 720), (63 / 1280, 48 / 720))
    BANNER_ICON = Template(Path(__file__).with_name("banner_icon.png"))
    BANNER_ICON_AREA: Rect = ((976 / 1280, 21 / 720), (1038 / 1280, 83 / 720))
    MIN_SIMILARITY = 0.93
    interval = 2.0

    # 左上角「自由模式」这几个字
    TITLE = ((76 / 1280, 10 / 720), (184 / 1280, 46 / 720))
    # 标题：这个位置会出现的字，遇到新的直接加进来
    TITLE_TEXTS = ("自由模式",)
    # 左边列表的标题（馅料、调味料、三明治签）的文字，不含左边的图标
    LIST_TITLE = ((95 / 1280, 72 / 720), (260 / 1280, 106 / 720))
    # 左边列表的标题：这个位置会出现的字，遇到新的直接加进来
    LIST_TITLE_TEXTS = ("馅料", "调味料", "三明治签")

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.similarity(self.TITLE_ICON_AREA, self.TITLE_ICON, label="左上角的篮子图标")
            >= self.MIN_SIMILARITY
            and screenshot.similarity(
                self.BANNER_ICON_AREA, self.BANNER_ICON, label="右上角的刀叉图标"
            )
            >= self.MIN_SIMILARITY
            and self._match_text(
                screenshot.read_text(self.TITLE, label="左上角的标题"), self.TITLE_TEXTS
            )
            is not None
        )

    def _list_is(self, screenshot: Screenshot, name: str) -> bool:
        """左边列表的标题是不是 name。"""
        text = screenshot.read_text(self.LIST_TITLE, label="左边列表的标题")
        return self._match_text(text, self.LIST_TITLE_TEXTS) == name
