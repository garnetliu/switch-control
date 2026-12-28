"""RecipeList：做料理的食谱模式，选食谱的列表。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect


class RecipeList(Screen):
    """右上角的横幅是「选择想做的食谱吧！」。左上角的标题「食谱模式」和自由模式的「自由模式」比不出差别，不用。"""

    description = "食谱模式"
    # 右上角的横幅：模板在截图上 ((918, 30), (1252, 76))（720p），每边放宽 6 像素找
    BANNER = Template(Path(__file__).with_name("recipe_list.png"))
    BANNER_AREA: Rect = ((912 / 1280, 24 / 720), (1258 / 1280, 82 / 720))
    MIN_SIMILARITY = 0.93
    interval = 2.0

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.similarity(self.BANNER_AREA, self.BANNER, label="右上角的横幅")
            >= self.MIN_SIMILARITY
        )
