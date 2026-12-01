"""大量出现刷闪用到的类型。"""

from typing import NamedTuple


class Outbreak(NamedTuple):
    """存档里的一个大量出现。"""

    # 在哪张地图（「帕底亚」「北上乡」「蓝莓学园」），number 是这张地图的第几个（从 0 数）
    region: str
    number: int
    # 种类的简体中文名，形态编号
    species: str
    form: int
    # 在地图上发现了没有（没发现时地图上显示问号）
    found: bool
    # 击败了几只，一共几只
    knockouts: int
    total: int
    # 中心的坐标 x、y、z
    center: tuple[float, float, float]


class Sandwich(NamedTuple):
    """一个自由模式的三明治：一份馅料和要放的调味料。"""

    filling: str
    condiments: tuple[str, ...]
    # 吃了会有的三种食力，比如 ("闪耀力", "称号力", "遭遇力")
    effects: tuple[str, ...]
