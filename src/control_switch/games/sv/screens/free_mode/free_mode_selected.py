"""FreeModeSelected：自由模式的列表里选着某一样。"""

import logging

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .free_mode import FreeMode


class FreeModeSelected(FreeMode):
    """自由模式，左边列表里黄色的那一行写的是 name。

    列表一屏 10 行，光标那一行整行是黄色；翻到别处时光标停在哪一行都有可能，所以每行都看。
    """

    # 第一行的上边、每行的高度，一屏几行
    FIRST_ROW_TOP = 0.171
    ROW_HEIGHT = 0.0736
    ROWS = 10
    # 一行里黄色底的范围、名字的范围（左右）
    ROW_X = (0.043, 0.458)
    NAME_X = (0.10, 0.36)
    # 黄色占比超过 CURSOR_MIN 的那一行是光标
    CURSOR_MIN = 0.3
    # 列表里会出现的名字：馅料、调味料、三明治签，取自 PokemonAutomation 的简体中文词表
    NAMES = (
        "长棍面包",
        "生菜",
        "番茄片",
        "小番茄块",
        "小黄瓜片",
        "酸黄瓜片",
        "洋葱片",
        "红洋葱",
        "青椒片",
        "红椒片",
        "黄椒片",
        "牛油果",
        "煎培根",
        "火腿片",
        "生火腿",
        "煎辣香肠",
        "香草香肠",
        "汉堡排",
        "毛崖蟹棒",
        "烟熏鱼片",
        "炸鱼片",
        "水煮蛋片",
        "烘蛋",
        "豆腐",
        "米饭",
        "面条",
        "土豆沙拉",
        "芝士片",
        "香蕉片",
        "草莓片",
        "苹果片",
        "奇异果片",
        "凤梨片",
        "小辣椒",
        "豆瓣菜",
        "罗勒",
        "蛋黄酱",
        "番茄酱",
        "黄芥末酱",
        "黄油",
        "花生酱",
        "辣酱",
        "盐",
        "胡椒",
        "酸奶",
        "鲜奶油",
        "奶油芝士",
        "莓果酱",
        "橘子酱",
        "橄榄油",
        "醋",
        "秘传：甜味料",
        "秘传：咸味料",
        "秘传：酸味料",
        "秘传：苦味料",
        "秘传：辣味料",
        "辣根",
        "咖喱粉",
        "芥末酱",
        "金色三明治签",
        "银色三明治签",
        "红旗子三明治签",
        "蓝旗子三明治签",
        "皮卡丘三明治签",
        "眨眼皮卡丘三明治签",
        "伊布三明治签",
        "笑脸伊布三明治签",
        "蓝珠珠三明治签",
        "绿珠珠三明治签",
        "红珠珠三明治签",
        "烟花祝庆三明治签",
        "勇者之剑三明治签",
        "魔法星星三明治签",
        "魔法甜心三明治签",
        "阳伞三明治签",
        "晴空花三明治签",
        "夕阳花三明治签",
        "朝霞花三明治签",
    )
    # 按一下十字键之后多看一会儿再补按：截图慢一拍时补按会多走一格，要转一整圈回来
    interval = 0.6

    def __init__(self, name: str) -> None:
        super().__init__()
        self.name = name
        self.description = f"自由模式选着{name}"

    def _row(self, index: int, x: tuple[float, float]) -> Rect:
        top = self.FIRST_ROW_TOP + self.ROW_HEIGHT * index
        return ((x[0], top + 0.008), (x[1], top + self.ROW_HEIGHT - 0.008))

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        for index in range(self.ROWS):
            yellow = screenshot.color_ratio(
                self._row(index, self.ROW_X), (20, 150, 180), (35, 255, 255), label="列表的光标"
            )
            if yellow > self.CURSOR_MIN:
                text = screenshot.read_text(self._row(index, self.NAME_X), label="光标那一行的名字")
                matched = self._match_text(text, self.NAMES)
                logging.info(f"要选{self.name}，光标那一行读出「{text}」，认成{matched}")
                return matched == self.name
        return False
