"""食谱列表：认出选中的食谱、按编号找到食谱，选中之后进选签子的界面开始做。"""

import logging
import re
import time

import cv2
import numpy as np

from control_switch.actions import capture, wait_until
from control_switch.games.sv import verify as sv_verify
from control_switch.games.sv.session import SvSession
from control_switch.types import Rect
from control_switch.verify import ImageChecker

from .view import FULL_SCREEN, watch


def recipe_rect(origin: tuple[float, float], size: tuple[float, float], i: int) -> Rect:
    """食谱列表里第 i 格（两列三行，从左到右、从上到下数）的某个小框；两格之间横向隔 0.26、纵向隔 0.277。"""
    column, row = i % 2, i // 2
    left, top = origin[0] + column * 0.26, origin[1] + row * 0.277
    return ((left, top), (left + size[0], top + size[1]))


def selected_recipe_cell(image: ImageChecker, sw: SvSession) -> int:
    """食谱列表里选中的是这一页第几格（0 到 5）；没有选中的箭头，或者不止一个，返回 -1。"""
    found = [
        i
        for i in range(6)
        if sv_verify.gradient_arrow(
            image, recipe_rect((0.112, 0.0731), (0.0521, 0.0825), i), sw.config, "食谱选中箭头"
        )
    ]
    return found[0] if len(found) == 1 else -1


def is_pick_arrow(image: ImageChecker, sw: SvSession) -> bool:
    """选三明治签子的界面：选中第一根签子的箭头。"""
    return sv_verify.gradient_arrow(
        image, ((0.0208, 0.1611), (0.0672, 0.2537)), sw.config, "签子选中箭头"
    )


def read_recipe_number(image: ImageChecker, rect: Rect) -> int:
    """读食谱左下角的编号，认不出是 0。编号是白色的粗体数字：白色变黑、其余变白，放大 3 倍、加白边再认。"""
    gray = image.crop(rect, "gray", label="食谱编号")
    black_on_white = np.where(gray >= 180, 0, 255).astype(np.uint8)
    enlarged = cv2.resize(black_on_white, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    padded = cv2.copyMakeBorder(enlarged, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
    ok, encoded = cv2.imencode(".png", padded)
    if not ok:
        return 0
    digits = re.sub(
        r"\D", "", ImageChecker(encoded.tobytes()).read_text(FULL_SCREEN, label="食谱编号")
    )
    number = int(digits) if digits else 0
    # 食谱一共 151 个
    return number if 0 < number <= 151 else 0


def recipe_numbers(image: ImageChecker) -> list[int]:
    """食谱列表这一页六格的编号，认不出（没有食谱、材料不够是半透明的）是 0。"""
    numbers = [
        read_recipe_number(image, recipe_rect((0.015, 0.240), (0.042, 0.048), i)) for i in range(6)
    ]
    # 个别认错的：前后两格差 2，中间这格就是前一格加 1
    for i in range(1, len(numbers) - 1):
        before, after = numbers[i - 1], numbers[i + 1]
        if before > 0 and after > 0 and before + 2 == after:
            numbers[i] = before + 1
    return numbers


def select_recipe(sw: SvSession, target: int) -> bool:
    """在食谱列表里选中编号 target 的食谱，按 A 进选签子的界面、再按 A 开始做。

    找到了返回 True；目标应该在这一页却没有（材料不够，食谱是半透明的）、往下翻 100 次也没有，返回 False。
    """
    logging.info(f"在食谱列表里找食谱 {target}")
    for _ in range(100):
        # 翻页之后等画面稳定
        time.sleep(0.2)
        numbers = recipe_numbers(capture(sw, "食谱的编号"))
        logging.info(f"这一页的食谱编号：{numbers}")
        shown = [number for number in numbers if number > 0]
        low = min(shown, default=0)
        if 0 < low <= target <= max(numbers):
            if target not in numbers:
                logging.warning(f"食谱 {target} 不在这一页，应该是材料不够")
                return False
            target_cell = numbers.index(target)
            selected_cell = wait_selected_recipe_cell(sw)
            if target_cell == selected_cell:
                logging.info(f"选中了食谱 {target}")
                start_sandwich(sw)
                return True
            if target_cell == selected_cell + 1:
                sw.controller.click("DRIGHT", 0.48)
                continue
        sw.controller.click("DDOWN", 0.48)
    logging.warning(f"翻了 100 次，还是没找到食谱 {target}")
    return False


def wait_selected_recipe_cell(sw: SvSession) -> int:
    """食谱列表里选中的是这一页第几格，最多等 10 秒，看不到选中的箭头就报错。"""
    try:
        image = wait_until(
            sw,
            lambda s: selected_recipe_cell(s, sw) >= 0,
            "食谱列表里选中的箭头",
            timeout=10.0,
        )
    except TimeoutError as error:
        raise RuntimeError("食谱列表里看不到选中食谱的箭头") from error
    return selected_recipe_cell(image, sw)


def start_sandwich(sw: SvSession) -> None:
    """选中食谱之后：按 A 进选签子的界面，再按 A 开始做；画面 3 秒还在原处就是那一下被吞了，再按。

    一共最多 60 秒，画面一直不变抛 TimeoutError。
    """
    deadline = time.monotonic() + 60.0
    sw.controller.click("A", 1.04)
    while (
        watch(
            sw,
            lambda s: selected_recipe_cell(s, sw) >= 0 or is_pick_arrow(s, sw),
            3.0,
            "选食谱之后的画面",
        )
        is not None
    ):
        if time.monotonic() >= deadline:
            raise TimeoutError("按了 60 秒 A，画面还停在食谱列表或选签子的界面，开始不了做三明治")
        sw.controller.click("A", 1.04)
    logging.info("进了做三明治的画面")
