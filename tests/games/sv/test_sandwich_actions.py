"""做三明治的操作（朱紫孵蛋和大量出现刷闪共用）：纯函数直接测，要看画面的用游戏画面模型测。

函数按名字在已加载的 control_switch 模块里找（拆文件、改名字的别名都不影响），画面识别里认不出内容的
（OCR、手的模板）换成读画面模型的假函数，别的识别（verify 里的）用 stage.set_verify 换。
"""

import importlib
import inspect
import sys
from collections.abc import Callable
from typing import Any, ClassVar

import pytest

for _name in ("control_switch.games.sv.outbreak", "control_switch.games.sv.incubator"):
    importlib.import_module(_name)


def function_named(name: str) -> Callable[..., Any]:
    """在已加载的 control_switch 模块里找定义这个名字的函数。"""
    found = {}
    for module_name, module in list(sys.modules.items()):
        if module_name.startswith("control_switch") and module is not None:
            value = vars(module).get(name)
            if inspect.isfunction(value) and value.__module__ == module_name:
                found[id(value)] = value
    assert len(found) == 1, f"按名字 {name} 找到 {len(found)} 个函数"
    return next(iter(found.values()))


def replace_function(stage: Any, name: str, fake: Callable[..., Any]) -> None:
    """把名叫 name 的函数在所有模块里引用它的地方都换成 fake。"""
    original = function_named(name)
    for module_name, module in list(sys.modules.items()):
        if module_name.startswith("control_switch") and module is not None:
            for attribute, value in list(vars(module).items()):
                if value is original:
                    stage.monkeypatch.setattr(module, attribute, fake)


def flat(rect: Any) -> tuple[float, ...]:
    """((左, 上), (右, 下)) 摊平成四个数，pytest.approx 不认嵌套。"""
    return (*rect[0], *rect[1])


def test_recipe_rect_steps_by_column_and_row() -> None:
    """食谱列表第 i 格的小框：两列三行，从左到右、从上到下数，横向隔 0.26、纵向隔 0.277。"""
    recipe_rect = function_named("recipe_rect")
    origin, size = (0.1, 0.2), (0.05, 0.08)
    assert flat(recipe_rect(origin, size, 0)) == pytest.approx((0.1, 0.2, 0.15, 0.28))
    assert flat(recipe_rect(origin, size, 1)) == pytest.approx((0.36, 0.2, 0.41, 0.28))
    assert flat(recipe_rect(origin, size, 2)) == pytest.approx((0.1, 0.477, 0.15, 0.557))
    assert flat(recipe_rect(origin, size, 5)) == pytest.approx((0.36, 0.754, 0.41, 0.834))


def test_hand_box_is_centered_on_the_hand_and_hand_sized() -> None:
    """手的框：以手的中心为中心，宽 0.071、高 0.106。"""
    hand_box = function_named("hand_box")
    assert flat(hand_box((0.5, 0.5))) == pytest.approx((0.4645, 0.447, 0.5355, 0.553))


@pytest.mark.parametrize(
    ("area", "expected"),
    [
        (((0.4, 0.4), (0.5, 0.5)), ((0.25, 0.25), (0.65, 0.65))),
        (((0.0, 0.0), (0.1, 0.1)), ((0.0, 0.0), (0.4, 0.4))),
        (((0.9, 0.9), (1.0, 1.0)), ((0.75, 0.75), (1.0, 1.0))),
    ],
    ids=["middle", "top-left-corner", "bottom-right-corner"],
)
def test_expand_box_grows_around_the_box_and_stays_on_screen(area: Any, expected: Any) -> None:
    """扩框：左上角往外扩 1.5 倍宽高，宽高变成 4 倍；不能超出画面（0 到 1）。"""
    expand_box = function_named("expand_box")
    assert flat(expand_box(area)) == pytest.approx(flat(expected))


@pytest.mark.parametrize(
    ("read", "expected"),
    [
        ([10, 0, 12, 20, 0, 0], [10, 11, 12, 20, 0, 0]),
        ([10, 0, 13, 20, 0, 0], [10, 0, 13, 20, 0, 0]),
        ([0, 5, 0, 0, 0, 9], [0, 5, 0, 0, 0, 9]),
        ([1, 2, 3, 4, 5, 7], [1, 2, 3, 4, 5, 7]),
    ],
    ids=["fills-one-missing", "gap-too-big", "neighbour-unreadable", "nothing-to-fill"],
)
def test_recipe_numbers_fills_a_misread_number_between_two_neighbours(
    stage: Any, read: list[int], expected: list[int]
) -> None:
    """一页六格的编号：中间一格认不出（0），而前后两格差 2，就是前一格加 1；别的情况不补。"""
    values = iter(read)
    replace_function(stage, "read_recipe_number", lambda *args: next(values))
    assert function_named("recipe_numbers")(object()) == expected


class RecipeList:
    """食谱列表：151 个食谱两列排，一页看三行六个；光标一行一行往下（DDOWN），DRIGHT 到右边一列，
    往下超出这一页就翻页；unavailable：材料不够、显示成认不出的食谱编号。
    """

    def __init__(self, stage: Any, unavailable: frozenset[int] = frozenset()) -> None:
        self.row = 0
        self.column = 0
        self.top = 0
        self.unavailable = unavailable
        self.started = 0
        stage.on_click = self.press
        replace_function(stage, "recipe_numbers", lambda image: self.numbers())
        replace_function(stage, "selected_recipe_cell", lambda image, sw: self.cell())
        replace_function(
            stage, "start_sandwich", lambda sw: setattr(self, "started", self.started + 1)
        )

    def numbers(self) -> list[int]:
        shown = [2 * (self.top + i // 2) + i % 2 + 1 for i in range(6)]
        return [n if n <= 151 and n not in self.unavailable else 0 for n in shown]

    def cell(self) -> int:
        return (self.row - self.top) * 2 + self.column

    def press(self, button: str) -> None:
        if button == "DDOWN" and self.row < 75:
            self.row += 1
            self.top = max(self.top, self.row - 2)
        elif button == "DRIGHT":
            self.column = 1


@pytest.mark.parametrize(
    ("target", "row", "column"), [(1, 0, 0), (17, 8, 0), (18, 8, 1), (151, 75, 0)]
)
def test_select_recipe_moves_the_cursor_onto_the_recipe_then_starts(
    stage: Any, target: int, row: int, column: int
) -> None:
    """选食谱：往下翻到这一页有目标，再移到目标那一格（目标在右边一格就按 DRIGHT），然后开始做；返回 True。"""
    world = RecipeList(stage)
    assert function_named("select_recipe")(stage.sw, target) is True
    assert (world.row, world.column) == (row, column)
    assert world.started == 1


def test_select_recipe_returns_false_when_recipe_is_greyed_out(stage: Any) -> None:
    """目标食谱应该在这一页，但是认不出（材料不够，食谱是半透明的）：返回 False，不开始做。"""
    world = RecipeList(stage, unavailable=frozenset({17}))
    assert function_named("select_recipe")(stage.sw, 17) is False
    assert world.started == 0


def test_select_recipe_gives_up_after_100_presses_when_recipe_does_not_exist(stage: Any) -> None:
    """目标编号比所有食谱都大（找不到）：往下翻 100 次之后返回 False，按的都是 DDOWN。"""
    world = RecipeList(stage)
    assert function_named("select_recipe")(stage.sw, 200) is False
    assert stage.clicks() == ["DDOWN"] * 100
    assert world.started == 0


class ItemList:
    """自由模式的材料列表：列表是循环的，DDOWN 往下一行，A 选上光标所在的那一项。"""

    def __init__(self, stage: Any, items: list[str], index: int = 0) -> None:
        self.items = items
        self.index = index
        self.chosen: list[str] = []
        stage.on_click = self.press
        replace_function(stage, "selected_item", lambda image: self.items[self.index])

    def press(self, button: str) -> None:
        if button == "DDOWN":
            self.index = (self.index + 1) % len(self.items)
        elif button == "A":
            self.chosen.append(self.items[self.index])


def test_pick_item_moves_down_to_the_item_then_presses_a(stage: Any) -> None:
    """在材料列表里往下找：到了那一项才按 A 选上；按键是 DDOWN×2、A。"""
    world = ItemList(stage, ["番茄", "香蕉", "生菜", "火腿"])
    function_named("pick_item")(stage.sw, "生菜")
    assert stage.clicks() == ["DDOWN", "DDOWN", "A"]
    assert world.chosen == ["生菜"]


def test_pick_item_wraps_around_the_list(stage: Any) -> None:
    """列表是循环的：目标在光标上面，往下转一圈到它。"""
    world = ItemList(stage, ["番茄", "香蕉", "生菜", "火腿"], index=3)
    function_named("pick_item")(stage.sw, "香蕉")
    assert world.chosen == ["香蕉"]
    assert stage.clicks() == ["DDOWN", "DDOWN", "A"]


def test_pick_item_raises_runtime_error_when_item_is_not_in_the_list(stage: Any) -> None:
    """转了一圈也没有：抛 RuntimeError，不按 A。"""
    ItemList(stage, ["番茄", "香蕉", "生菜"])
    with pytest.raises(RuntimeError, match="没有"):
        function_named("pick_item")(stage.sw, "火腿")
    assert "A" not in stage.clicks()


class FreeMode:
    """自由模式的几个界面：recipes（食谱列表）→ X → fillings（馅料列表）→ PLUS → condiments（调味料列表）
    → PLUS → pick（选签子）→ A → making（开始做）。swallow_plus：第几次 PLUS（从 0 数）被吞了。
    两个列表里的东西不一样，光标进列表时在第一项。
    """

    LISTS: ClassVar[dict[str, list[str]]] = {
        "fillings": ["香蕉", "生菜", "番茄"],
        "condiments": ["秘传：咸味料", "秘传：酸味料", "胡椒"],
    }

    def __init__(self, stage: Any, swallow_plus: tuple[int, ...] = ()) -> None:
        self.state = "recipes"
        self.index = 0
        self.swallow_plus = swallow_plus
        self.pluses = 0
        self.chosen: dict[str, list[str]] = {"fillings": [], "condiments": []}
        self.made: list[tuple[Any, ...]] = []
        stage.on_click = self.press
        replace_function(
            stage,
            "selected_item",
            lambda image: self.LISTS[self.state][self.index] if self.state in self.LISTS else None,
        )
        replace_function(stage, "is_pick_arrow", lambda image, sw: self.state == "pick")
        replace_function(
            stage,
            "run_sandwich_maker",
            lambda sw, read_powers=False: self.made.append((self.state,)) or ["小小力"],
        )

    def press(self, button: str) -> None:
        if self.state == "recipes" and button == "X":
            self.state, self.index = "fillings", 0
        elif self.state in self.LISTS and button == "DDOWN":
            self.index = (self.index + 1) % 3
        elif self.state in self.LISTS and button == "A":
            self.chosen[self.state].append(self.LISTS[self.state][self.index])
        elif self.state in self.LISTS and button == "PLUS":
            self.pluses += 1
            if self.pluses - 1 in self.swallow_plus:
                return
            self.state, self.index = ("condiments" if self.state == "fillings" else "pick"), 0
        elif self.state == "pick" and button == "A":
            self.state = "making"


def test_make_free_sandwich_picks_filling_and_condiments_then_starts_cooking(stage: Any) -> None:
    """自由模式：按 X 进馅料列表，选馅料，按 PLUS 到调味料列表，选两份调味料，按 PLUS 到选签子，按 A 开始做，
    返回做完读到的食力。
    """
    world = FreeMode(stage)
    powers = function_named("make_free_sandwich")(
        stage.sw, "生菜", ["秘传：酸味料", "秘传：酸味料"]
    )
    assert world.chosen == {"fillings": ["生菜"], "condiments": ["秘传：酸味料"] * 2}
    assert world.state == "making"
    assert world.made == [("making",)]
    assert powers == ["小小力"]


@pytest.mark.parametrize("swallowed", [0, 1], ids=["first-plus", "second-plus"])
def test_make_free_sandwich_presses_plus_again_when_it_is_swallowed(
    stage: Any, swallowed: int
) -> None:
    """按 PLUS 切到下一个界面那一下被吞了（画面没变）：要看画面，没切过去就再按；
    最后材料选对了，也进了选签子的界面开始做。
    """
    world = FreeMode(stage, swallow_plus=(swallowed,))
    function_named("make_free_sandwich")(stage.sw, "生菜", ["秘传：酸味料", "秘传：酸味料"])
    assert world.chosen == {"fillings": ["生菜"], "condiments": ["秘传：酸味料"] * 2}
    assert world.state == "making"
    assert world.pluses == 3


class TableScene:
    """桌子前：picnic（还在野餐的画面）、menu（桌子的菜单，选中「做料理」）、recipes（食谱列表）、dialog（对话）。
    按 A：picnic 且 swallow 用完了 → menu；menu → recipes（no_ingredients 为真时是 dialog）。
    """

    def __init__(self, stage: Any, swallow: int = 0, no_ingredients: bool = False) -> None:
        self.state = "picnic"
        self.swallow = swallow
        self.no_ingredients = no_ingredients
        stage.on_click = self.press
        stage.set_verify(
            is_picnic=lambda: self.state == "picnic",
            is_dialog=lambda: self.state == "dialog",
        )
        replace_function(stage, "is_table_menu_arrow", lambda image, sw: self.state == "menu")
        replace_function(
            stage, "selected_recipe_cell", lambda image, sw: 0 if self.state == "recipes" else -1
        )

    def press(self, button: str) -> None:
        if button != "A":
            return
        if self.state == "picnic":
            if self.swallow:
                self.swallow -= 1
            else:
                self.state = "menu"
        elif self.state == "menu":
            self.state = "dialog" if self.no_ingredients else "recipes"


def test_enter_recipe_list_presses_a_twice_and_returns_true(stage: Any) -> None:
    """桌子前：按 A 出桌子的菜单，再按 A（选「做料理」）进食谱列表；返回 True。"""
    TableScene(stage)
    assert function_named("enter_recipe_list")(stage.sw) is True
    assert stage.clicks() == ["A", "A"]


def test_enter_recipe_list_walks_forward_and_presses_a_when_first_a_was_swallowed(
    stage: Any,
) -> None:
    """第一下 A 被吞了（还在野餐的画面）：往前走一点再按 A，最后进到食谱列表。"""
    TableScene(stage, swallow=1)
    assert function_named("enter_recipe_list")(stage.sw) is True
    assert stage.clicks() == ["A", "A", "A"]
    assert any(entry[0] == "stick" for entry in stage.log)


def test_enter_recipe_list_returns_false_when_choosing_cooking_opens_a_dialog(stage: Any) -> None:
    """选了「做料理」之后出了对话（没有材料）：返回 False。"""
    TableScene(stage, no_ingredients=True)
    assert function_named("enter_recipe_list")(stage.sw) is False


class ListToPick:
    """食谱选中之后：list → A → pick（选签子）→ A → cooking。swallow：前几次 A 被吞了。"""

    def __init__(self, stage: Any, swallow: tuple[int, ...] = (), stuck: bool = False) -> None:
        self.state = "list"
        self.swallow = swallow
        self.stuck = stuck
        self.presses = 0
        stage.on_click = self.press
        replace_function(
            stage, "selected_recipe_cell", lambda image, sw: 0 if self.state == "list" else -1
        )
        replace_function(stage, "is_pick_arrow", lambda image, sw: self.state == "pick")

    def press(self, button: str) -> None:
        self.presses += 1
        if button != "A" or self.stuck or self.presses - 1 in self.swallow:
            return
        self.state = {"list": "pick", "pick": "cooking"}.get(self.state, self.state)


def test_start_sandwich_presses_a_into_pick_screen_then_a_to_cook(stage: Any) -> None:
    """选中食谱之后：按 A 进选签子的界面，再按 A 开始做；按键是 A、A。"""
    world = ListToPick(stage)
    function_named("start_sandwich")(stage.sw)
    assert stage.clicks() == ["A", "A"]
    assert world.state == "cooking"


def test_start_sandwich_presses_again_when_an_a_is_swallowed(stage: Any) -> None:
    """其中一下 A 被吞了（画面 3 秒还在原处）：再按；两下都被吞过一次，一共按 4 次，最后开始做。"""
    world = ListToPick(stage, swallow=(0, 2))
    function_named("start_sandwich")(stage.sw)
    assert stage.clicks() == ["A"] * 4
    assert world.state == "cooking"


def test_start_sandwich_raises_instead_of_pressing_forever_when_screen_never_changes(
    stage: Any,
) -> None:
    """画面一直停在食谱列表（按 A 没有任何反应）：过了一阵子要抛错（TimeoutError 或 RuntimeError），
    不能永远按 A 下去。
    """
    ListToPick(stage, stuck=True)
    start = stage.clock.now
    with pytest.raises((TimeoutError, RuntimeError)):
        function_named("start_sandwich")(stage.sw)
    assert stage.clock.now - start <= 180


class EatingScene:
    """吃三明治：按了 A 之后过 back_after 秒回到野餐；flicker：先在野餐的画面里亮 0.5 秒又消失（还在吃），
    之后才真正回到野餐。画面上读到 lines 里的字。
    """

    def __init__(self, stage: Any, back_after: float, flicker: bool = False) -> None:
        self.stage = stage
        self.back_after = back_after
        self.flicker = flicker
        self.first_click: float | None = None
        self.lines = [
            ("闪耀力：草", 0.9),
            ("称号力：草", 0.9),
            ("这是一句很长很长很长的带力的话不算", 0.9),
            ("小小力：草", 0.9),
            ("草", 0.9),
        ]
        stage.on_click = self.press
        stage.set_verify(is_picnic=lambda: self.picnic())
        shot = importlib.import_module("control_switch.actions.capture").ImageChecker
        stage.monkeypatch.setattr(
            shot, "text_lines", lambda _image, _rect, *, label: self.lines, raising=False
        )

    def press(self, button: str) -> None:
        if self.first_click is None:
            self.first_click = self.stage.clock.now

    def picnic(self) -> bool:
        if self.first_click is None:
            return False
        elapsed = self.stage.clock.now - self.first_click
        if self.flicker and self.back_after <= elapsed < self.back_after + 0.5:
            return True
        return elapsed >= self.back_after + (0.5 + 3.0 if self.flicker else 0.0)


def test_finish_eating_presses_a_until_back_at_picnic_and_reads_the_powers(stage: Any) -> None:
    """吃三明治：一直按 A 到回到野餐的画面；读到的食力是画面上带「力」的短行（不超过 12 个字），不重复。"""
    EatingScene(stage, back_after=6.0)
    powers = function_named("finish_eating")(stage.sw, True)
    assert powers == ["闪耀力：草", "称号力：草", "小小力：草"]
    assert set(stage.clicks()) == {"A"}


def test_finish_eating_does_not_read_powers_unless_asked(stage: Any) -> None:
    """read_powers 没开：返回空的。"""
    EatingScene(stage, back_after=3.0)
    assert function_named("finish_eating")(stage.sw) == []


def test_finish_eating_only_counts_picnic_that_is_still_there_a_second_later(stage: Any) -> None:
    """野餐的画面只闪了 0.5 秒又没了（还在吃）：不算吃完，继续按 A；真正回到野餐、过 1 秒还在才返回。"""
    world = EatingScene(stage, back_after=5.0, flicker=True)
    function_named("finish_eating")(stage.sw)
    assert world.first_click is not None
    assert stage.clock.now - world.first_click >= 5.0 + 0.5 + 3.0 + 1.0 - 0.01
