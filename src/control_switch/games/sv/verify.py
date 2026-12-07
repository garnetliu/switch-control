"""朱紫几个脚本共用的画面判断。大多只看传进来的截图；要连着几帧读到稳定的（box_title）会自己截图。"""

import re
import unicodedata
from functools import cache
from importlib.resources import files

import cv2
import numpy as np

from control_switch.actions import read_stable
from control_switch.types import Hsv, Rect
from control_switch.verify import ImageChecker

from .config import SvConfig
from .session import SvSession
from .types import MenuCursor


def has_dialog_box(image: ImageChecker, config: SvConfig) -> bool:
    """下方有对话框：左上角是黄色，框里大部分是暗色。"""
    # 对话框左上角的黄色小角标，黄色占比超过 0.3
    if (
        image.color_ratio(
            ((0.251, 0.724), (0.271, 0.741)), (20, 150, 180), (35, 255, 255), label="对话框角标"
        )
        <= 0.3
    ):
        return False
    # 框里的暗色底（BGR 三个通道都小于 60）占比超过 0.8。左边从文字左边缘之前开始，
    # 右边停在右下角翻页的小三角之前，左右离暗色底的边缘一样远（1080p 下暗色底 0.255 到 0.744）
    body = image.crop(((0.279, 0.75), (0.721, 0.88)), label="对话框暗底")
    dark = body.max(axis=2) < 60
    return float(dark.mean()) > 0.8


def is_dialog(image: ImageChecker, config: SvConfig) -> bool:
    """有对话框，并且右下角有翻页的小三角：按 A 或 B 能往下翻。"""
    if not has_dialog_box(image, config):
        return False
    # 右下角翻页的小三角（▽）：白色像素占比超过 0.03
    return (
        image.color_ratio(
            ((0.705, 0.845), (0.745, 0.900)), (0, 0, 200), (180, 60, 255), label="翻页三角"
        )
        > 0.03
    )


def is_battle_menu(image: ImageChecker, config: SvConfig) -> bool:
    """野生宝可梦战斗的指令菜单（战斗、宝可梦、包包、逃走）：右下角最后一行是「逃走」。"""
    return "逃走" in image.read_text(((0.81, 0.89), (0.89, 0.96)), label="战斗菜单逃走")


def gradient_arrow(image: ImageChecker, area: Rect, config: SvConfig, label: str) -> bool:
    """区域里有选中用的渐变箭头：黄绿色和青色的像素都够多。"""
    (left, top), (right, bottom) = area
    size = (right - left) * (bottom - top)
    # 黄绿色、青色的像素数占整张截图的比例，黄绿色超过 0.0002、青色超过 0.0001 才算有箭头
    return (
        image.color_ratio(area, (30, 150, 200), (48, 255, 255), label=label) * size > 0.0002
        and image.color_ratio(area, (75, 100, 150), (105, 255, 255), label=label) * size > 0.0001
    )


def is_prompt(image: ImageChecker, config: SvConfig) -> bool:
    """对话框带选择框（「是 / 否」）：选择框里有选中的箭头。"""
    # 选择框的箭头在这个范围里
    return has_dialog_box(image, config) and gradient_arrow(
        image, ((0.7156, 0.5435), (0.762, 0.7194)), config, "选择框箭头"
    )


def is_overworld(image: ImageChecker, config: SvConfig) -> bool:
    """野外：右下角有小地图。小地图圆心有人位置的黄色圆点，外圈上青、绿、黄、红四种颜色至少有三种。

    小地图跟着镜头转，圆点一直在圆心；外圈的色段跟着镜头转，所以只看每种颜色在圈上占多少，不看在哪。
    只看一种颜色不行：盒子画面那里是青色，野餐画面是绿色，沙漠地形孵化动画时整片地面都是土黄色。
    """
    # 人位置的黄色圆点（720p 下圆心 (1160, 598) 上下左右 6 像素），黄色占比超过 0.8。
    # 亮度下限 245：画面完全亮起来时圆点亮度是 252 到 255，飞行落地、读档后画面从黑慢慢变亮，
    # 没亮完时人还不能动，不算野外（见 docs/实测-野外判定.md）
    if (
        image.color_ratio(
            ((0.9016, 0.8222), (0.9109, 0.8389)), (20, 150, 245), (35, 255, 255), label="小地图圆点"
        )
        <= 0.8
    ):
        return False
    # 小地图外圈：圆心和两个半径（按画面高度的比例，正好落在外圈的细边上，取两圈防止偏一两个像素）
    center_x, center_y = 0.90625, 0.8333
    radii = (0.124, 0.128)
    # 青、绿、黄、红，每种可以有几段 HSV 范围；红色的 H 跨在 0 和 180 两头，分两段
    colors: tuple[tuple[tuple[Hsv, Hsv], ...], ...] = (
        (((80, 100, 150), (105, 255, 255)),),
        (((40, 100, 150), (80, 255, 255)),),
        (((20, 100, 150), (35, 255, 255)),),
        (((0, 80, 150), (10, 255, 255)), ((170, 80, 150), (180, 255, 255))),
    )
    bgr = image.bgr
    height, width = bgr.shape[:2]
    outer = max(radii)
    image.mark(
        (
            (center_x - outer * height / width, center_y - outer),
            (center_x + outer * height / width, center_y + outer),
        ),
        "小地图外圈",
    )
    angles = np.linspace(0, 2 * np.pi, 360, endpoint=False)
    cx, cy = center_x * width, center_y * height
    points = []
    for radius in radii:
        xs = np.clip((cx + radius * height * np.cos(angles)).astype(int), 0, width - 1)
        ys = np.clip((cy + radius * height * np.sin(angles)).astype(int), 0, height - 1)
        points.append(bgr[ys, xs])
    hsv = cv2.cvtColor(np.concatenate(points)[np.newaxis], cv2.COLOR_BGR2HSV)
    # 至少三种颜色在圈上各占 10% 以上：小地图上宝可梦的图标会挡住外圈的一段，
    # 挡住的那种颜色会不够（实测绿色被咕咕、斯魔茶的图标挡到只剩 6.5%）
    enough = sum(
        float(np.mean(np.any([cv2.inRange(hsv, low, high) > 0 for low, high in ranges], axis=0)))
        >= 0.1
        for ranges in colors
    )
    return enough >= 3


@cache
def _picnic_icon(name: str) -> np.ndarray:
    """野餐按键图标的白色模板（720p 下 20×20）：白色的部分是 True。"""
    path = files("control_switch.games.sv") / "data" / f"picnic_{name}.png"
    template = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if template is None:
        raise RuntimeError(f"读不到野餐按键图标的模板 {path}")
    return template > 0


def is_picnic(image: ImageChecker, config: SvConfig) -> bool:
    """野餐中：左下角 B、减号、Y 三个按键图标都在，并且没有对话框。

    每个图标框住白色的圆，按白色转成黑白图，缩到模板大小，和模板逐个像素比，一样的超过 90% 才算。
    圆里的字母是深色的，只有形状对上才行，桌布上白色的餐巾、碗沿凑不出这个图案。
    """
    # 三个图标白色圆的位置（720p 下 x 38 到 58，y 分别从 513、629、667 开始，各 20 像素）
    icons: tuple[tuple[str, Rect], ...] = (
        ("b", ((0.0297, 0.7125), (0.0453, 0.7403))),
        ("minus", ((0.0297, 0.8736), (0.0453, 0.9014))),
        ("y", ((0.0297, 0.9264), (0.0453, 0.9542))),
    )
    for name, rect in icons:
        template = _picnic_icon(name)
        white = cv2.inRange(
            image.crop(rect, "hsv", label=f"野餐按键{name}"), (0, 0, 200), (180, 40, 255)
        )
        white = cv2.resize(white, template.shape[::-1], interpolation=cv2.INTER_NEAREST) > 0
        if float(np.mean(white == template)) < 0.9:
            return False
    return not has_dialog_box(image, config)


def menu_cursor(image: ImageChecker, config: SvConfig) -> MenuCursor | None:
    """主菜单的光标在哪；画面不是主菜单（哪个位置都没有光标）返回 None。

    光标所在的那一项底色是黄色。每个能停的位置框一个范围，算黄色占比，取最高并且超过 ratio 的那个。
    范围是真机上把光标移到每一项量的；队伍第 4~6 格没量到，是按间隔推的。
    只看黄色会把别的画面也当成主菜单（盒子里放生确认的「是」、盒子里光标在队伍栏、选三明治签子），
    所以黄色够了之后还要右边面板的标题是「主菜单」。
    """
    # 左边：队伍 6 格，第一格的上边 0.1472，每格隔 0.1167、高 0.1125；最下面坐骑那一格下半截在画面外
    # 右边：六行，第一行的上边 0.2222，每行隔 0.0742、高 0.0736；
    # 「付费新增内容」只有下面写字的那一条整条是黄色（上面的图片只多一圈黄边），只框那一条
    places: list[tuple[MenuCursor, Rect]] = [
        *(
            (
                MenuCursor("party", slot),
                ((0.0414, 0.1472 + 0.1167 * slot), (0.3125, 0.2597 + 0.1167 * slot)),
            )
            for slot in range(6)
        ),
        (MenuCursor("ride", 0), ((0.0414, 0.8889), (0.3125, 1.0))),
        *(
            (
                MenuCursor("row", row),
                ((0.693, 0.2222 + 0.0742 * row), (0.9531, 0.2958 + 0.0742 * row)),
            )
            for row in range(6)
        ),
        (MenuCursor("paid", 0), ((0.693, 0.8375), (0.9531, 0.8931))),
    ]
    lower, upper = config.menu.yellow
    ratio, cursor = max(
        (
            (image.color_ratio(rect, lower, upper, label="主菜单光标"), cursor)
            for cursor, rect in places
        ),
        key=lambda item: item[0],
    )
    if ratio <= config.menu.ratio:
        return None
    # 右边面板的标题「主菜单」（过渡中半透明的画面里也读得出来）
    title: Rect = ((0.69, 0.165), (0.77, 0.208))
    return cursor if "主菜单" in image.read_text(title, label="主菜单标题") else None


def menu_row(image: ImageChecker, config: SvConfig) -> int:
    """主菜单光标在右边第几行（从 0 数）；光标不在右边的六行上返回 -1。"""
    cursor = menu_cursor(image, config)
    return cursor.number if cursor is not None and cursor.area == "row" else -1


def is_main_menu(image: ImageChecker, config: SvConfig) -> bool:
    """主菜单：光标在主菜单的某一项上。"""
    return menu_cursor(image, config) is not None


def box_title(sw: SvSession) -> int:
    """盒子画面的盒子编号：连着 3 帧读到一样的才返回。

    打开盒子时画面先半透明地闪一下、黑屏，才真正出来，半透明时也读得出编号，只看一帧会读早了。
    等了 timeout 秒还没稳定抛 TimeoutError。
    """
    return read_stable(
        sw,
        lambda image: (
            int(match.group(1))
            if (
                match := re.search(
                    r"盒子\s*(\d+)",
                    unicodedata.normalize(
                        "NFKC", image.read_text(((0.34, 0.11), (0.56, 0.165)), label="盒子编号")
                    ),
                )
            )
            else None
        ),
        "盒子编号",
    )
