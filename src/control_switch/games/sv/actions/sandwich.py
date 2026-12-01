"""做三明治：在野餐的桌子前打开食谱列表、选食谱或者进自由模式选材料，把材料放到面包上，吃掉。

照 PokemonAutomation 的 eat_egg_sandwich_at_picnic、run_sandwich_maker。孵蛋和大量出现刷闪都用。
"""

import logging
import math
import re
import time
from collections.abc import Callable
from functools import cache
from importlib.resources import files
from typing import Literal

import cv2
import numpy as np

from control_switch.flow import capture, press_until, read_stable, wait_until
from control_switch.games.sv import verify as sv_verify
from control_switch.games.sv.session import SvSession
from control_switch.types import Push, Rect
from control_switch.vision import ImageChecker

# 整个画面
FULL_SCREEN: Rect = ((0.0, 0.0), (1.0, 1.0))

SandwichState = Literal["picnic", "menu", "recipes", "dialog", "unknown"]


def watch(
    sw: SvSession, condition: Callable[[ImageChecker], bool], seconds: float, what: str
) -> ImageChecker | None:
    """看画面最多 seconds 秒，condition 满足就返回那张截图；一直没满足返回 None，不报错。"""
    deadline = time.monotonic() + seconds
    while True:
        image = capture(sw, what)
        if condition(image):
            return image
        if time.monotonic() >= deadline:
            return None
        time.sleep(sw.config.wait.interval)


def is_table_menu_arrow(image: ImageChecker, sw: SvSession) -> bool:
    """桌子的菜单（做料理、更改配置……）里，选中第一项「做料理」的箭头。"""
    return sv_verify.gradient_arrow(image, ((0.7161, 0.3213), (0.7625, 0.4139)), sw.config)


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
            image, recipe_rect((0.112, 0.0731), (0.0521, 0.0825), i), sw.config
        )
    ]
    return found[0] if len(found) == 1 else -1


def is_pick_arrow(image: ImageChecker, sw: SvSession) -> bool:
    """选三明治签子的界面：选中第一根签子的箭头。"""
    return sv_verify.gradient_arrow(image, ((0.0208, 0.1611), (0.0672, 0.2537)), sw.config)


def read_recipe_number(image: ImageChecker, rect: Rect) -> int:
    """读食谱左下角的编号，认不出是 0。编号是白色的粗体数字：白色变黑、其余变白，放大 3 倍、加白边再认。"""
    gray = image.crop(rect, "gray")
    black_on_white = np.where(gray >= 180, 0, 255).astype(np.uint8)
    enlarged = cv2.resize(black_on_white, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    padded = cv2.copyMakeBorder(enlarged, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
    ok, encoded = cv2.imencode(".png", padded)
    if not ok:
        return 0
    digits = re.sub(r"\D", "", ImageChecker(encoded.tobytes()).read_text(FULL_SCREEN))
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


def sandwich_state(sw: SvSession) -> SandwichState:
    """看桌子前现在是什么画面，最多看 30 秒：回到了野餐、桌子菜单、食谱列表、对话，或者认不出。"""
    config = sw.config
    deadline = time.monotonic() + 30.0
    while True:
        image = capture(sw, "桌子前")
        if sv_verify.is_picnic(image, config):
            return "picnic"
        if is_table_menu_arrow(image, sw):
            return "menu"
        if selected_recipe_cell(image, sw) != -1:
            return "recipes"
        if sv_verify.is_dialog(image, config):
            return "dialog"
        if time.monotonic() >= deadline:
            return "unknown"
        time.sleep(config.wait.interval)


def enter_recipe_list(sw: SvSession) -> bool:
    """在桌子前打开食谱列表，打开了返回 True；选了「做料理」之后出了对话（没有材料）返回 False。

    按 A 之后等 0.8 秒；最多 60 秒。
    """
    logging.info("在桌子前打开食谱列表")
    sw.click("A", 0.8)
    start = time.monotonic()
    opened_menu = False
    while True:
        if time.monotonic() - start > 60.0:
            raise TimeoutError("60 秒了还是没打开食谱列表")
        state = sandwich_state(sw)
        if state == "picnic":
            logging.info("回到了野餐的画面，第一下 A 可能被吞了，往前走一点再按 A")
            sw.follow((Push(0.0, 1.0, 0.8, 0.32),))
            sw.click("A", 0.8)
        elif state == "menu":
            logging.info("看到「做料理」的选择箭头，按 A 进食谱列表")
            opened_menu = True
            sw.click("A", 0.8)
        elif state == "recipes":
            logging.info("看到食谱列表")
            # 等列表画完
            time.sleep(1.0)
            return True
        elif state == "dialog":
            if opened_menu:
                logging.warning("选了「做料理」之后出了对话，没有材料")
                return False
            sw.click("A", 0.8)
        else:
            raise RuntimeError("30 秒了还是认不出桌子前是什么画面，进不了食谱列表")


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
                sw.click("DRIGHT", 0.48)
                continue
        sw.click("DDOWN", 0.48)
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
    """选中食谱之后：按 A 进选签子的界面，再按 A 开始做；画面 3 秒还在原处就是那一下被吞了，再按。"""
    sw.click("A", 1.04)
    while (
        watch(
            sw,
            lambda s: selected_recipe_cell(s, sw) >= 0 or is_pick_arrow(s, sw),
            3.0,
            "选食谱之后的画面",
        )
        is not None
    ):
        sw.click("A", 1.04)
    logging.info("进了做三明治的画面")


@cache
def hand_template(kind: str) -> np.ndarray:
    """手的模板：白色的部分是 1，其余是 0。kind 是 "free"（空手）或 "grabbing"（抓着东西）。"""
    path = files("control_switch.games.sv") / "data" / f"sandwich_hand_{kind}.png"
    template = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if template is None:
        raise RuntimeError(f"读不到手的模板 {path}")
    return (template > 0).astype(np.uint8)


def hand_in_image(image: ImageChecker, kind: str, area: Rect) -> tuple[float, float] | None:
    """在 area 里找做三明治的手，返回手的中心（占画面宽高的比例）；没有返回 None。

    手是白色的、有黑边：找白色的连通区域，大小、宽高比、白色占外框的比例、形状都和模板差不多的就是手
    （上游 SandwichHandMatcher）。空手至少占画面的 0.00193，抓着东西的至少 0.00174；
    宽高比和白色比例的误差不超过 15%，和模板形状不一样的像素不超过 10%。
    """
    template = hand_template(kind)
    min_ratio = 0.00193 if kind == "free" else 0.00174
    image.mark(area)
    bgr = image.bgr
    height, width = bgr.shape[:2]
    (left, top), (right, bottom) = area
    x0, y0 = round(left * width), round(top * height)
    x1, y1 = round(right * width), round(bottom * height)
    mask = cv2.inRange(bgr[y0:y1, x0:x1], (150, 150, 150), (255, 255, 255))
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, connectivity=8)
    template_aspect = template.shape[1] / template.shape[0]
    template_fill = float(template.mean())
    best: tuple[float, tuple[float, float]] | None = None
    for i in range(1, count):
        x, y, w, h, size = (int(value) for value in stats[i])
        if size < min_ratio * height * width:
            continue
        if abs(w / h / template_aspect - 1) > 0.15:
            continue
        if abs(size / (w * h) / template_fill - 1) > 0.15:
            continue
        piece = (labels[y : y + h, x : x + w] == i).astype(np.uint8)
        resized = cv2.resize(template, (w, h), interpolation=cv2.INTER_NEAREST)
        mismatch = float(np.abs(resized.astype(float) - piece.astype(float)).mean())
        if mismatch > 0.1:
            continue
        center = ((x0 + float(centroids[i][0])) / width, (y0 + float(centroids[i][1])) / height)
        if best is None or mismatch < best[0]:
            best = (mismatch, center)
    return None if best is None else best[1]


def is_plate_label_yellow(image: ImageChecker) -> bool:
    """盘子的标签是黄色：从盘子里抓着东西时标签会变黄，没抓着（盘子空了）不变。黄色至少占画面的 0.0000965。"""
    yellow = cv2.inRange(
        image.crop(((0.397, 0.268), (0.600, 0.312))), (0, 161, 180), (100, 255, 255)
    )
    height, width = image.bgr.shape[:2]
    return int(np.count_nonzero(yellow)) >= 0.0000965 * height * width


def run_sandwich_maker(sw: SvSession, read_powers: bool = False) -> list[str]:
    """做三明治：把盘子里的香蕉一片一片放到面包上，放完加上面包、插签子，吃掉。

    照上游 run_sandwich_maker，只做一种材料、一个盘子（正中间）：
    每一片都是空手找到盘子上方、按住 A 抓起、抓着移到目标框、松开 A 放下。一份最多放三片，盘子空了就停。
    返回吃的时候读到的食力（read_powers 为真才读）。
    """
    # 最开始手所在的框；中间的盘子（上面的标签）的框；三片香蕉要放的框
    initial: Rect = ((0.440, 0.455), (0.552, 0.634))
    plate: Rect = ((0.455, 0.130), (0.545, 0.160))
    targets: tuple[Rect, ...] = (
        ((0.386, 0.507), (0.446, 0.562)),
        ((0.470, 0.507), (0.530, 0.562)),
        ((0.554, 0.507), (0.614, 0.562)),
    )
    logging.info("开始做三明治")
    try:
        wait_until(
            sw,
            lambda s: hand_in_image(s, "free", initial) is not None,
            "做三明治时最开始的手",
            timeout=30.0,
        )
    except TimeoutError as error:
        raise RuntimeError("做三明治一开始就没找到手") from error
    # 等盘子的标签出来
    time.sleep(2.4)
    move_hand(sw, "free", False, initial, initial)
    move_hand(sw, "grabbing", True, FULL_SCREEN, initial)

    placed = 0
    while placed < len(targets):
        end, _ = move_hand(sw, "free", False, FULL_SCREEN, plate)
        end, plate_yellow = move_hand(
            sw, "grabbing", True, expand_box(end), targets[placed], check_label=True
        )
        if not plate_yellow:
            logging.warning("抓着的时候盘子的标签没变黄，当作盘子空了")
            break
        placed += 1
        logging.info(f"放好了第 {placed} 片")

    # 放完香蕉等面包出来
    time.sleep(0.5)
    image = watch(
        sw,
        lambda s: hand_in_image(s, "grabbing", FULL_SCREEN) is not None,
        30.0,
        "上面的面包",
    )
    if image is None:
        raise RuntimeError("放完香蕉之后没看到抓着上面面包的手")
    location = hand_in_image(image, "grabbing", FULL_SCREEN)
    assert location is not None
    move_hand(sw, "grabbing", False, expand_box(hand_box(location)), plate)
    # 加了面包之后连按 A 5 秒插签子
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        sw.click("A", 0.2)
    logging.info("三明治做好了")
    return finish_eating(sw, read_powers)


def finish_eating(sw: SvSession, read_powers: bool = False) -> list[str]:
    """吃三明治：一直按 A，直到回到野餐的画面；认到之后等 1 秒再看一次，还在才算。最多 80 秒。

    read_powers 为真时把途中画面上带「力」字的短行都读下来返回（做完之后会显示得到的食力，一行是「闪耀力：草」这样），
    不读就返回空的。
    """
    config = sw.config
    deadline = time.monotonic() + 80.0
    powers: list[str] = []

    def back_at_picnic(image: ImageChecker) -> bool:
        if read_powers:
            for text, _ in image.text_lines(FULL_SCREEN):
                if "力" in text and len(text) <= 12 and text not in powers:
                    powers.append(text)
        return sv_verify.is_picnic(image, config)

    while True:
        press_until(
            sw,
            lambda: sw.click("A", 0),
            back_at_picnic,
            "吃完三明治回到野餐",
            timeout=max(deadline - time.monotonic(), 0.0),
        )
        time.sleep(1.0)
        if sv_verify.is_picnic(capture(sw, "吃完了吗"), config):
            logging.info("吃完了，回到野餐")
            return powers


def hand_box(location: tuple[float, float]) -> Rect:
    """以手的中心为中心、手那么大（宽 0.071、高 0.106）的框（上游 hand_location_to_box）。"""
    x, y = location
    return ((x - 0.0355, y - 0.053), (x + 0.0355, y + 0.053))


def expand_box(area: Rect) -> Rect:
    """把手的框往外扩，下一次在这里找手（上游 expand_box）：左上角往外扩 1.5 倍宽高，宽高变成 4 倍。"""
    (left, top), (right, bottom) = area
    width, height = right - left, bottom - top
    x = max(0.0, left - width * 1.5)
    y = max(0.0, top - height * 1.5)
    return ((x, y), (x + min(width * 4, 1.0 - x), y + min(height * 4, 1.0 - y)))


def find_hand(
    sw: SvSession, kind: str, area: Rect, seconds: float
) -> tuple[tuple[float, float], ImageChecker] | None:
    """在 area 里找手，最多找 seconds 秒；area 里没有就再在整个画面里找一次。返回手的中心和那张截图。"""
    deadline = time.monotonic() + seconds
    while True:
        image = capture(sw, "找手")
        location = hand_in_image(image, kind, area)
        if location is None and area != FULL_SCREEN:
            location = hand_in_image(image, kind, FULL_SCREEN)
        if location is not None:
            return location, image
        if time.monotonic() >= deadline:
            return None
        time.sleep(sw.config.wait.interval)


def recover_hand(
    sw: SvSession, kind: str, pressing_a: bool
) -> tuple[tuple[float, float], ImageChecker]:
    """5 秒没找到手：手可能在屏幕边上。往右下推到头（4 秒）再往左推一点（0.8 秒），每次推完等 0.8 秒，
    然后在整个画面里找 1 秒。找不到抛 RuntimeError。"""
    logging.info("没找到手，把它移到画面中间再在整个画面里找")
    for x, y, seconds in ((1.0, -1.0, 4.0), (-1.0, 0.0, 0.8)):
        sw.push("LEFT", x, y, seconds)
        time.sleep(0.8)
    found = find_hand(sw, kind, FULL_SCREEN, 1.0)
    if found is None:
        raise RuntimeError(f"移到画面中间之后还是没找到{'抓着东西的' if pressing_a else ''}手")
    return found


def move_hand(
    sw: SvSession,
    kind: str,
    pressing_a: bool,
    start: Rect,
    end: Rect,
    check_label: bool = False,
) -> tuple[Rect, bool]:
    """把手从 start 里移到 end（上游 move_sandwich_hand_and_check_if_plates_empty）。

    每一轮找到手的位置，按距离推一下摇杆（推 0.16 秒，推完等 0.08 秒）：按 16:9 算屏幕上的距离，
    4 格（宽度的 1/4）以内按距离推，再远满推；手的中心进了 end 的框就算到了，最多 120 秒。
    pressing_a 为真时一直按着 A，到了松开，等 0.1 秒让手把东西放下。check_label 为真时，到了的那一刻看盘子的标签是不是黄色。
    返回手最后所在的框，和盘子的标签是不是黄色（没看就是 False）。
    """
    target = ((end[0][0] + end[1][0]) / 2, (end[0][1] + end[1][1]) / 2)
    half_width = (end[1][0] - end[0][0]) / 2
    half_height = (end[1][1] - end[0][1]) / 2
    area = start
    deadline = time.monotonic() + 120.0
    if pressing_a:
        sw.press("A")
    try:
        while True:
            found = find_hand(sw, kind, area, 5.0) or recover_hand(sw, kind, pressing_a)
            location, image = found
            box_around_hand = hand_box(location)
            area = expand_box(box_around_hand)
            dx, dy = target[0] - location[0], target[1] - location[1]
            if abs(dx) < half_width and abs(dy) < half_height:
                logging.info(f"手到了目标框里 {location}")
                return box_around_hand, check_label and is_plate_label_yellow(image)
            if time.monotonic() > deadline:
                raise TimeoutError("120 秒了，手还是没移到目标框里")
            real_x, real_y = dx * 16, dy * 9
            distance = math.hypot(real_x, real_y)
            push = min(distance * 0.25, 1.0)
            sw.push("LEFT", real_x * push / distance, -real_y * push / distance, 0.16)
            time.sleep(0.08)
    finally:
        if pressing_a:
            sw.release("A")
            if kind == "grabbing":
                time.sleep(0.1)


def has_a_hint(image: ImageChecker) -> bool:
    """野餐时左边有 A 按钮的提示（「聊天」）：身边有宝可梦在跟前。白色像素占比超过 0.05。"""
    return image.color_ratio(((0.020, 0.590), (0.055, 0.650)), (0, 0, 200), (180, 40, 255)) > 0.05


def clear_mons_in_front(sw: SvSession) -> None:
    """桌子前、篮子前有宝可梦挡着时（左边出现 A 的提示），吹口哨等它们让开：每 30 秒吹一次，最多 40 次。"""
    for _ in range(40):
        deadline = time.monotonic() + 30.0
        while True:
            if not has_a_hint(capture(sw, "前面有没有宝可梦挡着")):
                return
            if time.monotonic() >= deadline:
                break
            time.sleep(sw.config.wait.interval)
        logging.info("有宝可梦挡在前面，吹口哨等 30 秒")
        sw.click("R", 0)
    raise TimeoutError("20 分钟了，前面的宝可梦还是没让开")


# ---- 自由模式 ----

# 自由模式的材料列表：一屏 10 行，第 0 行顶边的位置和每行的高度
_LIST_TOP = 0.172
_LIST_ROW = 0.0741


def selected_item(image: ImageChecker) -> str | None:
    """自由模式的材料列表里选中的那一行的名字：选中的行底色是黄的。没有选中的行返回 None。"""

    def yellow(row: int) -> float:
        top = _LIST_TOP + _LIST_ROW * row
        return image.color_ratio(
            ((0.05, top + 0.01), (0.45, top + _LIST_ROW - 0.01)), (20, 150, 180), (35, 255, 255)
        )

    row = max(range(10), key=yellow)
    if yellow(row) < 0.3:
        return None
    top = _LIST_TOP + _LIST_ROW * row
    # 选中的行底色有花纹，名字后面会多读出几个「。」
    text = image.read_text(((0.10, top), (0.37, top + _LIST_ROW)))
    # 只有一个字的名字（盐、醋）读不出来，返回「？」，这样往下找的时候不会卡在这一行
    return re.sub(r"[。.·…\s]+", "", text) or "？"


def pick_item(sw: SvSession, name: str) -> None:
    """在自由模式的材料列表里往下找到 name，按 A 选上。列表是循环的，转回开头还没找到抛 RuntimeError。"""
    # 一个列表里最多看多少行
    limit = 80
    first = read_stable(sw, selected_item, "自由模式选中的材料")
    current = first
    for _ in range(limit):
        if current == name:
            sw.click("A", 0.6)
            logging.info(f"选了{name}")
            return
        sw.click("DDOWN", 0.25)
        current = read_stable(sw, selected_item, "自由模式选中的材料")
        if current == first:
            break
    raise RuntimeError(f"自由模式的列表里没有{name}，材料可能用完了")


def make_free_sandwich(sw: SvSession, filling: str, condiments: list[str]) -> list[str]:
    """光标在食谱列表上时用：进自由模式，选一份 filling 和 condiments 里的调料，做完吃掉，返回读到的食力。

    食谱列表按 X 进自由模式，先是馅料的列表，选完按 + 到调味料的列表，再按 + 到三明治签，按 A 开始料理。
    只放一份馅料时盘子在正中间，和照食谱做香蕉的一样，用同一套放法。
    """
    sw.click("X", 0)
    wait_until(sw, lambda s: selected_item(s) is not None, "自由模式的馅料列表", timeout=30.0)
    pick_item(sw, filling)
    sw.click("PLUS", 1.0)
    for name in condiments:
        pick_item(sw, name)
    sw.click("PLUS", 1.5)
    # 三明治签用默认选中的第一个
    sw.click("A", 0)
    return run_sandwich_maker(sw, read_powers=True)
