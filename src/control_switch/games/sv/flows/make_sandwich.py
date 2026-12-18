"""MakeSandwich：野餐时用自由模式做一个三明治吃掉。"""

import logging
import math
from collections.abc import Sequence

from control_switch.clients import Device
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session
from control_switch.types import Button, Rect

from ..screens import (
    FreeModeChosen,
    FreeModeCondiments,
    FreeModeFillings,
    FreeModePicks,
    FreeModeSelected,
    Picnic,
    PicnicTableMenu,
    RecipeList,
    SandwichBreadHint,
    SandwichHand,
    SandwichPickHint,
    SandwichResult,
)


class MakeSandwich(Flow[Session[BaseConfig], None]):
    """野餐时走到桌子前，用自由模式挑一种馅料和几样调味料，用第一种签子做三明治，吃完回到野餐。要从 OpenPicnic 开好、桌子摆好的野餐开始。

    1. 往前走一点，按 A 打开桌子的菜单，选「做料理」进食谱模式，按 X 换成自由模式。
    2. 馅料列表里按下找到 filling 按 A；按加号到调味料，按上找到每一样按 A（秘传调味料在列表最后，往上找近）；
       每按一下 A 都看挑好的格子多了一格才算挑上。按加号到签子，按 A 开始做。
    3. 馅料一片一片放：张开的手挪到盘子上，按住 A 抓起来，挪到面包上的下一个位置松开。
       「加上面包」的提示出来就是盘子空了：游戏自己让手抓着上面那片面包，挪到 BREAD 按 A 放下，
       再按 A 插签子。
    4. 吃的动画放完出结果画面，按 A 回到野餐。回到野餐后不能再按 A，会打开桌子的菜单。

    照 PokemonAutomation 的 run_sandwich_maker，只做一种馅料、一个盘子（正中间）。
    """

    # 从野餐开始的位置往前走几秒到桌子前
    WALK_SECONDS = 0.24
    # 中间那个盘子（盘子下面的标签）、三片馅料放在面包上的位置
    PLATE: Rect = ((0.455, 0.130), (0.545, 0.160))
    TARGETS: tuple[Rect, ...] = (
        ((0.386, 0.507), (0.446, 0.562)),
        ((0.470, 0.507), (0.530, 0.562)),
        ((0.554, 0.507), (0.614, 0.562)),
    )
    # 上面那片面包放下时手要在的位置：面包松手后会往下落一段，所以比下面那片面包的中心偏上；
    # 框要小，不然手停在框边上面包就放歪了。实测 720p 下手在 (665, 370) 放下，面包偏右约 12 像素、偏下约 10 像素，
    # 框的中心定在 (646, 351)，左右各 8 像素、上下各 6 像素（中心在 357 时放下还偏下一点）
    BREAD: Rect = ((0.498, 0.479), (0.511, 0.496))
    # 挪手：每次推摇杆几秒；推的力度是离目标的距离（按 16:9 的实际长度）乘 STICK_GAIN，最大推满
    STICK_SECONDS = 0.16
    STICK_GAIN = 0.25
    # 挪一次手最多推几次摇杆，还没到就报错
    MAX_PUSHES = 50
    # 插签子之后先放展示的动画，不按 A 会一直放；按 A 跳过之后放吃的动画，吃的不能跳过。
    # 展示的动画没有能认的画面，插签子那一下算在内固定按几次 A、每次隔几秒
    SKIP_PRESSES = 16
    SKIP_INTERVAL = 1.0

    def __init__(
        self,
        sw: Session[BaseConfig],
        device: Device,
        filling: str,
        condiments: Sequence[str],
    ) -> None:
        super().__init__(sw, device)
        self._filling = filling
        self._condiments = tuple(condiments)

    def run(self) -> None:
        logging.info(f"做三明治：{self._filling}、{'、'.join(self._condiments)}")
        self._choose_ingredients()
        self._place_fillings()
        self._finish()
        logging.info("三明治吃完了")

    def _press(self, button: Button) -> None:
        self._device.controller.click(button, 0)

    def _choose_ingredients(self) -> None:
        """从野餐走到桌子前，进自由模式挑好馅料、调味料、签子，按 A 开始做，等到张开的手出来。"""
        controller = self._device.controller
        controller.stick("LEFT", 0, controller.STICK_MAX, self.WALK_SECONDS)
        self.press_until(lambda: self._press("A"), PicnicTableMenu())
        self.press_until(lambda: self._press("A"), RecipeList())
        self.press_until(lambda: self._press("X"), FreeModeFillings())
        self._choose("DDOWN", self._filling, 1)
        self.press_until(lambda: self._press("PLUS"), FreeModeCondiments())
        for index, condiment in enumerate(self._condiments):
            self._choose("DUP", condiment, 2 + index)
        self.press_until(lambda: self._press("PLUS"), FreeModePicks())
        self.press_until(lambda: self._press("A"), SandwichHand(grabbing=False))

    def _choose(self, direction: Button, name: str, count: int) -> None:
        """按 direction 挪到 name，按 A 挑上，直到挑好的一共有 count 样。"""
        self.press_until(lambda: self._press(direction), FreeModeSelected(name))
        self.press_until(lambda: self._press("A"), FreeModeChosen(count))

    def _place_fillings(self) -> None:
        """一片一片放馅料，「加上面包」的提示出来就停。三个位置都放了还没出来，等它出来。"""
        controller = self._device.controller
        for target in self.TARGETS:
            if not self._move_hand(grabbing=False, target=self.PLATE):
                return
            controller.press("A")
            try:
                placed = self._move_hand(grabbing=True, target=target)
            finally:
                controller.release("A")
            if not placed:
                return
        self.wait_for(SandwichBreadHint())

    def _move_hand(self, *, grabbing: bool, target: Rect, stop_at_bread_hint: bool = True) -> bool:
        """推摇杆把手挪进 target，到了返回 True；中途「加上面包」的提示出来了返回 False。

        stop_at_bread_hint=False：提示出来也接着挪（挪上面那片面包时提示一直在）。

        每次看到手在哪，朝 target 的中心推一下，离得越远推得越重。推了 MAX_PUSHES 次还没到抛 RuntimeError。
        """
        (left, top), (right, bottom) = target
        center_x, center_y = (left + right) / 2, (top + bottom) / 2
        controller = self._device.controller
        for _ in range(self.MAX_PUSHES):
            hand = SandwichHand(grabbing)
            if stop_at_bread_hint:
                found = self.wait_for((hand, lambda: True), (SandwichBreadHint(), lambda: False))
            else:
                found = self.wait_for((hand, lambda: True))
            if not found:
                return False
            assert hand.position is not None
            x, y = hand.position
            if left <= x <= right and top <= y <= bottom:
                return True
            # 画面是 16:9，比例坐标换成实际长度再算方向
            dx, dy = (center_x - x) * 16, (center_y - y) * 9
            distance = math.hypot(dx, dy)
            strength = min(distance * self.STICK_GAIN, 1.0) * controller.STICK_MAX / distance
            controller.stick(
                "LEFT", round(dx * strength), round(-dy * strength), self.STICK_SECONDS
            )
        raise RuntimeError(f"推了 {self.MAX_PUSHES} 次摇杆，手还没挪到 {target}")

    def _finish(self) -> None:
        """上面那片面包挪到正中放下、插签子、跳过展示的动画，等吃完的结果画面，按 A 回到野餐。"""
        self._move_hand(grabbing=True, target=self.BREAD, stop_at_bread_hint=False)
        self.press_until(lambda: self._press("A"), SandwichPickHint())
        for _ in range(self.SKIP_PRESSES):
            self._press("A")
            self._sw.pause(self.SKIP_INTERVAL)
        self.press_until(lambda: self._press("A"), SandwichResult())
        self.press_until(lambda: self._press("A"), Picnic())
