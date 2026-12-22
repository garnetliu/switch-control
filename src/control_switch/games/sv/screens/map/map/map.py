"""Map：地图（野外按 Y），放大到多少都算。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Point, Rect


class Map(Screen):
    """左上角是「地图」两个字，左边竖着一列指南针、书、卡片三个图标。

    标题栏的底色跟着手机的主题变（白色、绿色带皮卡丘等），所以标题只认文字；左边三个图标哪个主题都一样，按图比。
    打开地图时先出地图，约 1.5 秒后标题栏、左边的按钮和地图上的图标才出来。
    """

    description = "地图"
    # 左边一列三个图标，每边比图标放宽 6 像素找（720p）
    COMPASS = Template(Path(__file__).with_name("compass_icon.png"))
    COMPASS_AREA: Rect = ((194 / 1280, 260 / 720), (246 / 1280, 313 / 720))
    BOOK = Template(Path(__file__).with_name("book_icon.png"))
    BOOK_AREA: Rect = ((194 / 1280, 314 / 720), (246 / 1280, 367 / 720))
    CARD = Template(Path(__file__).with_name("card_icon.png"))
    CARD_AREA: Rect = ((194 / 1280, 367 / 720), (246 / 1280, 419 / 720))
    MIN_SIMILARITY = 0.93
    # 地图刚打开时北朝上、人在正中间：人的位置，和截图上画方向的箭头多长（占画面高度的比例）
    PLAYER: Point = (640 / 1280, 354 / 720)
    ARROW_LENGTH = 150 / 720
    # 左上角「地图」两个字
    TITLE = ((228 / 1280, 90 / 720), (282 / 1280, 124 / 720))
    # 标题：这个位置会出现的字，遇到新的直接加进来
    TITLE_TEXTS = ("地图",)
    # 按 Y 之后约 1.6 秒标题才出来
    interval = 2.5

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            all(
                screenshot.similarity(area, icon, label=label) >= self.MIN_SIMILARITY
                for area, icon, label in (
                    (self.COMPASS_AREA, self.COMPASS, "左边的指南针图标"),
                    (self.BOOK_AREA, self.BOOK, "左边的书图标"),
                    (self.CARD_AREA, self.CARD, "左边的卡片图标"),
                )
            )
            and self._match_text(
                screenshot.read_text(self.TITLE, label="左上角的标题"), self.TITLE_TEXTS
            )
            is not None
        )
