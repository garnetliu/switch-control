"""Map：地图（野外按 Y），放大到多少都算。"""

from pathlib import Path

from ..template_screen import TemplateScreen


class Map(TemplateScreen):
    """左上角是地图的图标和「地图」两个字。

    打开地图时先出地图，约 1.5 秒后标题栏、左边的按钮和地图上的图标才出来，所以比标题。
    """

    description = "地图"
    TEMPLATES = (
        (
            Path(__file__).with_name("map.png"),
            ((180 / 1280, 86 / 720), (290 / 1280, 126 / 720)),
        ),
    )
    # 按 Y 之后约 1.6 秒标题才出来
    interval = 2.5
