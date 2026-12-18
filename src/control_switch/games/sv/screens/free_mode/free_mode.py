"""FreeMode：做料理的自由模式，自己挑馅料、调味料、签子。"""

from pathlib import Path

from control_switch.clients import Screenshot

from ..template_screen import TemplateScreen


class FreeMode(TemplateScreen):
    """左上角是篮子图标和「自由模式」，右上角「自由发挥吧！」左边是绿色的刀叉圆形图标。

    两个图标是背景透明的模板，只比图标本身：后面的底色跟着野餐的桌布变。
    食谱模式左上角的篮子图标一样，文字是「食谱模式」，右上角是别的图标。
    左边的列表是馅料、调味料、签子里的哪一个，由子类用 _list_is 再认。
    """

    description = "自由模式"
    TEMPLATES = (
        (Path(__file__).with_name("title_icon.png"), ((24 / 1280, 9 / 720), (57 / 1280, 42 / 720))),
        (
            Path(__file__).with_name("banner_icon.png"),
            ((982 / 1280, 27 / 720), (1032 / 1280, 77 / 720)),
        ),
    )
    interval = 2.0

    # 左上角「自由模式」这几个字
    TITLE = ((76 / 1280, 10 / 720), (184 / 1280, 46 / 720))
    # 左边列表的标题（馅料、调味料、三明治签）的文字，不含左边的图标
    LIST_TITLE = ((95 / 1280, 72 / 720), (260 / 1280, 106 / 720))

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and screenshot.has_text(
            self.TITLE, "自由模式", label="左上角的标题"
        )

    def _list_is(self, screenshot: Screenshot, name: str) -> bool:
        """左边列表的标题是不是 name。"""
        return screenshot.has_text(self.LIST_TITLE, name, label="左边列表的标题")
