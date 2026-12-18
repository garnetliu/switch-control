"""Map：地图（野外按 Y），放大到多少都算。"""

from pathlib import Path

from control_switch.clients import Screenshot
from control_switch.types import Point

from ..template_screen import TemplateScreen


class Map(TemplateScreen):
    """左上角是「地图」两个字，左边竖着一列指南针、书、卡片三个图标。

    标题栏的底色跟着手机的主题变（白色、绿色带皮卡丘等），所以标题只认文字；左边三个图标哪个主题都一样，按图比。
    打开地图时先出地图，约 1.5 秒后标题栏、左边的按钮和地图上的图标才出来。
    """

    description = "地图"
    TEMPLATES = (
        (
            Path(__file__).with_name("compass_icon.png"),
            ((200 / 1280, 266 / 720), (240 / 1280, 307 / 720)),
        ),
        (
            Path(__file__).with_name("book_icon.png"),
            ((200 / 1280, 320 / 720), (240 / 1280, 361 / 720)),
        ),
        (
            Path(__file__).with_name("card_icon.png"),
            ((200 / 1280, 373 / 720), (240 / 1280, 413 / 720)),
        ),
    )
    # 地图刚打开时北朝上、人在正中间：人的位置，和截图上画方向的箭头多长（占画面高度的比例）
    PLAYER: Point = (640 / 1280, 354 / 720)
    ARROW_LENGTH = 150 / 720
    # 左上角「地图」两个字
    TITLE = ((228 / 1280, 90 / 720), (282 / 1280, 124 / 720))
    # 按 Y 之后约 1.6 秒标题才出来
    interval = 2.5

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and screenshot.has_text(
            self.TITLE, "地图", label="左上角的标题"
        )
