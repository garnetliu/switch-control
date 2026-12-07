"""做三明治：把盘子里的馅料一片一片放到面包上，放完加上面包、插签子，吃掉。

照 PokemonAutomation 的 run_sandwich_maker。
"""

import logging
import time

from control_switch.actions import capture, press_until, wait_until
from control_switch.games.sv import verify as sv_verify
from control_switch.games.sv.session import SvSession
from control_switch.types import Rect
from control_switch.verify import ImageChecker

from .hand import expand_box, hand_box, hand_in_image, move_hand
from .view import FULL_SCREEN, watch


def run_sandwich_maker(sw: SvSession, read_powers: bool = False) -> list[str]:
    """做三明治：把盘子里的馅料一片一片放到面包上，放完加上面包、插签子，吃掉。

    照上游 run_sandwich_maker，只做一种材料、一个盘子（正中间）：
    每一片都是空手找到盘子上方、按住 A 抓起、抓着移到目标框、松开 A 放下。一份最多放三片，盘子空了就停。
    返回吃的时候读到的食力（read_powers 为真才读）。
    """
    # 最开始手所在的框；中间的盘子（上面的标签）的框；三片馅料要放的框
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

    # 放完馅料等面包出来
    time.sleep(0.5)
    image = watch(
        sw,
        lambda s: hand_in_image(s, "grabbing", FULL_SCREEN) is not None,
        30.0,
        "上面的面包",
    )
    if image is None:
        raise RuntimeError("放完馅料之后没看到抓着上面面包的手")
    location = hand_in_image(image, "grabbing", FULL_SCREEN)
    assert location is not None
    move_hand(sw, "grabbing", False, expand_box(hand_box(location)), plate)
    # 加了面包之后连按 A 5 秒插签子
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        sw.controller.click("A", 0.2)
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
            for text, _ in image.text_lines(FULL_SCREEN, label="食力"):
                if "力" in text and len(text) <= 12 and text not in powers:
                    powers.append(text)
        return sv_verify.is_picnic(image, config)

    while True:
        press_until(
            sw,
            lambda: sw.controller.click("A", 0),
            back_at_picnic,
            "吃完三明治回到野餐",
            timeout=max(deadline - time.monotonic(), 0.0),
        )
        time.sleep(1.0)
        if sv_verify.is_picnic(capture(sw, "吃完了吗"), config):
            logging.info("吃完了，回到野餐")
            return powers
