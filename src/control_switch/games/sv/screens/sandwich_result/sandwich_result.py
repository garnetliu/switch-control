"""SandwichResult：三明治吃完的结果画面。"""

from itertools import product
from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect


class SandwichResult(Screen):
    """右上角列着得到的食力，第一行写着「某某力：属性」，底下是星星和三明治的名字。

    星星的个数会变，不按星星认。画面停着等按 A，按了约 1.6 秒回到野餐。
    三行食力一定有，从上往下一行一行淡入，每行最前面的白色双箭头图标比字晚出来；
    第三行的图标和同一个文件夹里的模板（只有白色箭头，其余透明）比到 MIN_SCORE 才算，这时三行的字都在。
    图标完整出来时 0.99 左右，正在淡入时最高 0.6，别的画面上这个位置最高 0.79。
    """

    description = "三明治的结果"
    # 右上角的三行食力：每行左边是名字（「蛋蛋力」「团战力：电」），右边是等级（「Lv.2」），行距 70 像素（1080p 上）。
    # 等级只框「Lv.」后面的数字：数字在 x=1871～1888，「Lv.」的点到 x=1866 为止
    ROW_TOP = 0.04
    ROW_HEIGHT = 0.045
    ROW_STEP = 70 / 1080
    ROWS = 3
    NAME_X = (0.645, 0.83)
    LEVEL_X = (1869 / 1920, 1898 / 1920)
    # 每行最前面的图标：箭头在 x=1211～1226，左右各留一点
    ICON_X = (1195 / 1920, 1245 / 1920)
    ICON = Template(Path(__file__).with_name("power_icon.png"))
    MIN_SCORE = 0.9
    # 食力和属性的名字取自神奇宝贝百科「三明治」页面；蛋蛋力不带属性，其余写成「食力：属性」
    UNTYPED_POWERS = ("蛋蛋力",)
    TYPED_POWERS = (
        "称号力",
        "团战力",
        "掉物力",
        "小小力",
        "遭遇力",
        "捕获力",
        "经验力",
        "大大力",
        "闪耀力",
    )
    TYPES = (
        "一般",
        "火",
        "水",
        "电",
        "草",
        "冰",
        "格斗",
        "毒",
        "地面",
        "飞行",
        "超能力",
        "虫",
        "岩石",
        "幽灵",
        "龙",
        "恶",
        "钢",
        "妖精",
    )
    POWER_TEXTS = UNTYPED_POWERS + tuple(map("：".join, product(TYPED_POWERS, TYPES)))
    # 插好签子之后一直按 A 跳过展示的动画，每按一下多久没出来就再按；吃的动画不能跳过，这时按 A 没反应
    interval = 1.0
    # 插好签子到结果画面最多几秒：不跳过展示要 46 秒
    timeout = 90.0

    def _check(self, screenshot: Screenshot) -> bool:
        last = self._row(self.ROWS - 1, self.ICON_X)
        score = screenshot.similarity(last, self.ICON, label=f"第 {self.ROWS - 1} 个食力的图标")
        return score >= self.MIN_SCORE

    def powers(self) -> tuple[tuple[str, int], ...]:
        """得到的食力，从上往下每行是（名字，等级）；名字认不出、等级读不出数字的行不算。"""
        powers: list[tuple[str, int]] = []
        for index in range(self.ROWS):
            name = self.screenshot.read_text(
                self._row(index, self.NAME_X), label=f"第 {index} 个食力"
            )
            power = self._match_text(name, self.POWER_TEXTS)
            if power is None:
                continue
            level = self.screenshot.read_text(
                self._row(index, self.LEVEL_X), label=f"第 {index} 个食力的等级"
            )
            digits = "".join(char for char in level if char.isdigit())
            if not digits:
                continue
            powers.append((power, int(digits)))
        return tuple(powers)

    def _row(self, index: int, x: tuple[float, float]) -> Rect:
        top = self.ROW_TOP + self.ROW_STEP * index
        return (x[0], top), (x[1], top + self.ROW_HEIGHT)
