"""control_switch.games.sv.actions：存档、开主菜单、主菜单选行、开野餐、收野餐（朱紫几个脚本共用）。

每一步按完都看画面：用一个游戏画面模型（按键让它变化，时间也会让它变化），
control_switch.games.sv.verify 里的识别函数换成读这个模型的函数。
"""

import importlib
from types import ModuleType
from typing import Any

import pytest

from control_switch.games.sv.types import MenuCursor

actions: ModuleType = importlib.import_module("control_switch.games.sv.actions")


class SaveWorld:
    """存档的画面：野外、主菜单、确认框、存档中（菜单还在）、字没出完的对话、存完的对话。

    野外按 X 开菜单；菜单按 R 出确认框（存完之后按 B 回到野外）；确认框按 A 开始存档，
    存档中菜单还在画面上，saving 秒之后出现字没出完的对话，再过 typing 秒字出完；
    存完的对话按 B 回到菜单。swallow_x：前几次 X 被游戏吞了。
    """

    def __init__(
        self, stage: Any, saving: list[float] | None = None, typing: float = 2.0, swallow_x: int = 0
    ) -> None:
        self.stage = stage
        self.phase = "overworld"
        self.saved = False
        # 每次进入存档中状态时用掉第一项（用完了用 5 秒）
        self.savings = list(saving or [])
        self.saving = 5.0
        self.typing = typing
        self.swallow_x = swallow_x
        self.since = stage.clock.now
        stage.on_click = self.press
        stage.set_verify(
            is_overworld=lambda: self.now() == "overworld",
            is_main_menu=lambda: self.now() in ("menu", "saving"),
            is_prompt=lambda: self.now() == "prompt",
            is_dialog=lambda: self.now() == "dialog",
            has_dialog_box=lambda: self.now() in ("prompt", "typing", "dialog"),
        )

    def now(self) -> str:
        elapsed = self.stage.clock.now - self.since
        if self.phase == "saving" and elapsed >= self.saving:
            self.go("typing")
        if self.phase == "typing" and elapsed >= self.typing:
            self.go("dialog")
        return self.phase

    def go(self, phase: str) -> None:
        self.phase = phase
        self.since = self.stage.clock.now

    def press(self, button: str) -> None:
        phase = self.now()
        if phase == "overworld" and button == "X":
            if self.swallow_x:
                self.swallow_x -= 1
            else:
                self.go("menu")
        elif phase == "menu" and button == "R" and not self.saved:
            self.go("prompt")
        elif phase == "menu" and button == "B" and self.saved:
            self.go("overworld")
        elif phase == "prompt" and button == "A":
            self.saving = self.savings.pop(0) if self.savings else 5.0
            self.go("saving")
        elif phase == "saving" and button == "R":
            self.go("prompt")
        elif phase == "dialog" and button == "B":
            self.saved = True
            self.go("menu")


def test_save_game_presses_x_r_a_b_b_through_the_states(stage: Any) -> None:
    """存档：野外按 X，主菜单按 R，确认框按 A，存完的对话按 B，菜单再按 B；按键依次是 X、R、A、B、B，正常返回。
    存档中菜单还在画面上（5 秒）也不重按 R，字没出完的对话框也不按键，只等。
    """
    SaveWorld(stage)
    actions.save_game(stage.sw)
    assert stage.clicks() == ["X", "R", "A", "B", "B"]


def test_save_game_presses_x_again_when_first_x_is_swallowed(stage: Any) -> None:
    """野外按 X 没反应（被游戏吞了）：还在野外就再按 X，之后照常存完。"""
    SaveWorld(stage, swallow_x=1)
    actions.save_game(stage.sw)
    assert stage.clicks() == ["X", "X", "R", "A", "B", "B"]


def test_save_game_presses_r_again_when_confirmation_never_leads_to_dialog(stage: Any) -> None:
    """按了确认之后菜单一直在（超过 10 秒还没出存完的对话）：认为确认没按上，回到菜单按 R 再来，
    按键依次是 X、R、A、R、A、B、B。
    """
    SaveWorld(stage, saving=[15.0, 5.0])
    actions.save_game(stage.sw)
    assert stage.clicks() == ["X", "R", "A", "R", "A", "B", "B"]


def test_save_game_does_not_press_anything_while_dialog_text_is_still_appearing(
    stage: Any,
) -> None:
    """字没出完的对话框（有对话框、没有翻页的小三角）：不按键，只等；字出完（出现小三角）才按 B。"""
    start = stage.clock.now
    done = [False]

    def press(button: str) -> None:
        done[0] = True

    stage.on_click = press
    stage.set_verify(
        is_overworld=lambda: done[0],
        is_main_menu=lambda: False,
        is_prompt=lambda: False,
        is_dialog=lambda: not done[0] and stage.clock.now - start >= 3.0,
        has_dialog_box=lambda: not done[0],
    )
    actions.save_game(stage.sw)
    assert stage.clicks() == ["B"]
    assert stage.clock.now - start >= 3.0


def test_save_game_raises_timeout_error_when_screen_never_changes(stage: Any) -> None:
    """画面一直是野外、按 X 没有任何反应：一直按 X，超时后抛 TimeoutError。"""
    stage.set_verify(
        is_overworld=lambda: True,
        is_main_menu=lambda: False,
        is_prompt=lambda: False,
        is_dialog=lambda: False,
        has_dialog_box=lambda: False,
    )
    with pytest.raises(TimeoutError):
        actions.save_game(stage.sw)
    assert set(stage.clicks()) == {"X"}


def test_save_game_raises_timeout_error_when_nothing_is_recognized(stage: Any) -> None:
    """画面什么都认不出来：不按键，超时后抛 TimeoutError。"""
    stage.set_verify(
        is_overworld=lambda: False,
        is_main_menu=lambda: False,
        is_prompt=lambda: False,
        is_dialog=lambda: False,
        has_dialog_box=lambda: False,
    )
    with pytest.raises(TimeoutError):
        actions.save_game(stage.sw)
    assert stage.clicks() == []


def test_main_menu_open_presses_x_again_when_first_press_is_swallowed(stage: Any) -> None:
    """开主菜单：第一次 X 被吞了，隔几秒没出菜单就再按一次 X，菜单出来就停。"""
    presses: list[str] = []
    stage.on_click = presses.append
    stage.set_verify(is_main_menu=lambda: len(presses) >= 2)
    actions.main_menu_open(stage.sw)
    assert stage.clicks() == ["X", "X"]


def left_column(party: int) -> list[MenuCursor]:
    """主菜单左边一列从上到下：队伍里有宝可梦的格子，最后是坐骑。"""
    return [*(MenuCursor("party", slot) for slot in range(party)), MenuCursor("ride", 0)]


def right_column() -> list[MenuCursor]:
    """主菜单右边一列从上到下：六行，最后是「付费新增内容」。"""
    return [*(MenuCursor("row", row) for row in range(6)), MenuCursor("paid", 0)]


class MenuWorld:
    """主菜单：光标在 cursor 上，菜单是左右两列（左边队伍 party 格加坐骑，右边六行加付费新增内容）。

    DDOWN、DUP 在本列里上下移一格（到头不动）；DLEFT、DRIGHT 换到另一列：land 是 "top" 落在最上面一格，
    "same" 落在和现在同样位置的那一格（另一列没有那么多就落在最后一格）。A 进这一项（菜单消失），
    swallow_a：前几次 A 被吞了。
    画面识别用 menu_cursor 和 is_main_menu 两个函数，都从同一个状态算出来。
    """

    def __init__(
        self,
        stage: Any,
        cursor: MenuCursor,
        swallow_a: int = 0,
        party: int = 3,
        land: str = "top",
    ) -> None:
        self.left = left_column(party)
        self.right = right_column()
        assert cursor in self.left or cursor in self.right, f"光标停不上去：{cursor}"
        self.cursor = cursor
        self.open = True
        self.swallow_a = swallow_a
        self.land = land
        stage.on_click = self.press
        stage.set_verify(
            menu_cursor=lambda: self.cursor if self.open else None,
            is_main_menu=lambda: self.open,
        )

    def press(self, button: str) -> None:
        if not self.open:
            return
        on_left = self.cursor in self.left
        column, other = (self.left, self.right) if on_left else (self.right, self.left)
        index = column.index(self.cursor)
        if button == "DDOWN":
            self.cursor = column[min(index + 1, len(column) - 1)]
        elif button == "DUP":
            self.cursor = column[max(index - 1, 0)]
        elif (button == "DRIGHT" and on_left) or (button == "DLEFT" and not on_left):
            self.cursor = other[0 if self.land == "top" else min(index, len(other) - 1)]
        elif button == "A":
            if self.swallow_a:
                self.swallow_a -= 1
            else:
                self.open = False


def test_main_menu_to_row_moves_down_then_presses_a(stage: Any) -> None:
    """主菜单光标在第 0 行、要进第 2 行：按 DDOWN 两下，再按 A。"""
    world = MenuWorld(stage, MenuCursor("row", 0))
    actions.main_menu_to_row(stage.sw, 2)
    assert stage.clicks() == ["DDOWN", "DDOWN", "A"]
    assert world.cursor == MenuCursor("row", 2)
    assert not world.open


def test_main_menu_to_row_moves_up_when_cursor_is_below(stage: Any) -> None:
    """光标在第 3 行、要进第 1 行：按 DUP 两下，再按 A。"""
    MenuWorld(stage, MenuCursor("row", 3))
    actions.main_menu_to_row(stage.sw, 1)
    assert stage.clicks() == ["DUP", "DUP", "A"]


def test_main_menu_to_row_moves_right_first_when_cursor_is_on_party_column(stage: Any) -> None:
    """光标在左边的队伍栏上：先按 DRIGHT 到右边，再往下到第 1 行，按 A。"""
    MenuWorld(stage, MenuCursor("party", 2))
    actions.main_menu_to_row(stage.sw, 1)
    assert stage.clicks() == ["DRIGHT", "DDOWN", "A"]


def test_main_menu_to_row_presses_a_again_when_first_a_is_swallowed(stage: Any) -> None:
    """A 被吞了（菜单还在）：隔一会儿再按一次 A，进去为止。"""
    MenuWorld(stage, MenuCursor("row", 1), swallow_a=1)
    actions.main_menu_to_row(stage.sw, 1)
    assert stage.clicks() == ["A", "A"]


class PicnicWorld:
    """野餐的画面：野外 → X 开菜单 → 选行按 A 进野餐（动画里画面还是野外）→ 野餐；
    野餐里按 Y 出结束的确认框，确认框按 A 回到野外。swallow_y：前几次 Y 被吞了。

    animation：进野餐的动画放几秒（inf 就是一直放不完）；blank：开头这么多秒画面什么都认不出；
    riding：人骑着坐骑，进野餐时弹「骑着坐骑宝可梦时无法野餐！」，按 A 关掉对话、按 PLUS 下坐骑（回到野外）。
    """

    def __init__(
        self,
        stage: Any,
        phase: str,
        swallow_y: int = 0,
        animation: float = 3.0,
        blank: float = 0.0,
        riding: bool = False,
    ) -> None:
        self.stage = stage
        self.phase = phase
        self.row = 0
        self.swallow_y = swallow_y
        self.animation = animation
        self.blank = blank
        self.riding = riding
        self.start = stage.clock.now
        self.since = stage.clock.now
        stage.on_click = self.press
        stage.set_verify(
            is_overworld=lambda: self.now() in ("overworld", "animation"),
            is_main_menu=lambda: self.now() == "menu",
            menu_cursor=lambda: MenuCursor("row", self.row) if self.now() == "menu" else None,
            is_picnic=lambda: self.now() == "picnic",
            is_prompt=lambda: self.now() == "prompt",
            has_dialog_box=lambda: self.now() in ("prompt", "riding_dialog"),
        )
        # 对话框里的字：_riding_dialog 用 read_text 看
        shot = importlib.import_module("control_switch.actions.capture").ImageChecker
        stage.monkeypatch.setattr(
            shot,
            "read_text",
            lambda _image, _rect, *, label: (
                "骑着坐骑宝可梦时无法野餐！" if self.now() == "riding_dialog" else ""
            ),
            raising=False,
        )

    def now(self) -> str:
        if self.stage.clock.now - self.start < self.blank:
            return "blank"
        if self.phase == "animation" and self.stage.clock.now - self.since >= self.animation:
            self.phase = "picnic"
        return self.phase

    def press(self, button: str) -> None:
        phase = self.now()
        if phase == "overworld" and button == "X":
            self.phase = "menu"
        elif phase == "menu" and button == "DDOWN":
            self.row += 1
        elif phase == "menu" and button == "A":
            if self.riding:
                self.phase = "riding_dialog"
            else:
                self.phase = "animation"
                self.since = self.stage.clock.now
        elif phase == "riding_dialog" and button == "A":
            self.phase = "overworld"
        elif phase == "overworld" and button == "PLUS":
            self.riding = False
        elif phase == "picnic" and button == "Y":
            if self.swallow_y:
                self.swallow_y -= 1
            else:
                self.phase = "prompt"
        elif phase == "prompt" and button == "A":
            self.phase = "overworld"


def test_open_picnic_opens_menu_moves_to_picnic_row_and_waits_for_animation(stage: Any) -> None:
    """开野餐：野外按 X，主菜单里往下移到「野餐」那一行（第 2 行）按 A；进野餐的动画里画面还像野外，
    不能再按 X，等到野餐的画面出来。按键依次是 X、DDOWN、DDOWN、A。
    """
    world = PicnicWorld(stage, "overworld")
    actions.open_picnic(stage.sw)
    assert stage.clicks() == ["X", "DDOWN", "DDOWN", "A"]
    assert world.phase == "picnic"


def test_close_picnic_presses_y_until_prompt_then_a_until_overworld(stage: Any) -> None:
    """收野餐：按 Y 直到出确认框（第一次 Y 被吞了就再按），按 A 直到回到野外。按键依次是 Y、Y、A。"""
    world = PicnicWorld(stage, "picnic", swallow_y=1)
    actions.close_picnic(stage.sw)
    assert stage.clicks() == ["Y", "Y", "A"]
    assert world.phase == "overworld"


def test_close_picnic_raises_timeout_error_when_prompt_never_appears(stage: Any) -> None:
    """按 Y 一直没有确认框：超时（25 秒）抛 TimeoutError，按的都是 Y。"""
    PicnicWorld(stage, "picnic", swallow_y=10**6)
    with pytest.raises(TimeoutError):
        actions.close_picnic(stage.sw)
    assert set(stage.clicks()) == {"Y"}


def test_open_picnic_closes_riding_dialog_dismounts_and_opens_again(stage: Any) -> None:
    """骑着坐骑开野餐：按 A 进野餐后弹出「无法野餐」的对话：按 A 关掉对话、按 PLUS 下坐骑，再重新开，
    最后进到野餐。按键依次是 X、DDOWN、DDOWN、A（弹对话）、A（关对话）、PLUS，然后再开一次（X ……最后 A）。
    """
    world = PicnicWorld(stage, "overworld", riding=True)
    actions.open_picnic(stage.sw)
    clicks = stage.clicks()
    assert clicks[:4] == ["X", "DDOWN", "DDOWN", "A"]
    assert clicks[4:6] == ["A", "PLUS"]
    assert clicks[6] == "X"
    assert clicks[-1] == "A"
    assert clicks.count("PLUS") == 1
    assert not world.riding
    assert world.phase == "picnic"


def test_open_picnic_gives_up_after_its_own_timeout_when_picnic_never_appears(stage: Any) -> None:
    """一直开不成野餐：开野餐的总时间不超过报错里写的 120 秒（多一点点：最后一轮的按键和截图），不能
    因为里面等「野餐的画面」又给一整个 120 秒而拖到 240 秒。前 100 秒画面认不出，之后能按 X 开菜单、
    进野餐，但进野餐的动画一直放不完。
    """
    PicnicWorld(stage, "overworld", animation=float("inf"), blank=100.0)
    start = stage.clock.now
    with pytest.raises(TimeoutError):
        actions.open_picnic(stage.sw)
    assert stage.clock.now - start <= 130.0


class ExitWorld:
    """退回野外要用到的画面：phase 是 "menu"（主菜单）、"dialog"（野外弹着对话框，小地图还在）、
    "picnic"、"prompt"（结束野餐的确认框）、"overworld"、"stuck"（按什么都没反应的画面）。
    主菜单、对话框按 B 回到野外；野餐按 Y 出确认框，确认框按 A 回到野外。
    """

    def __init__(self, stage: Any, phase: str) -> None:
        self.phase = phase
        stage.on_click = self.press
        stage.set_verify(
            is_overworld=lambda: self.phase in ("overworld", "dialog"),
            has_dialog_box=lambda: self.phase in ("dialog", "prompt"),
            is_picnic=lambda: self.phase == "picnic",
            is_prompt=lambda: self.phase == "prompt",
            is_main_menu=lambda: self.phase == "menu",
        )

    def press(self, button: str) -> None:
        if self.phase in ("menu", "dialog") and button == "B":
            self.phase = "overworld"
        elif self.phase == "picnic" and button == "Y":
            self.phase = "prompt"
        elif self.phase == "prompt" and button == "A":
            self.phase = "overworld"


def test_exit_to_overworld_does_nothing_when_already_in_overworld(stage: Any) -> None:
    """已经在野外（没有对话框）：一个键都不按。"""
    ExitWorld(stage, "overworld")
    actions.exit_to_overworld(stage.sw)
    assert stage.clicks() == []


def test_exit_to_overworld_presses_b_once_from_main_menu(stage: Any) -> None:
    """从主菜单出发：按一下 B 回到野外。"""
    world = ExitWorld(stage, "menu")
    actions.exit_to_overworld(stage.sw)
    assert stage.clicks() == ["B"]
    assert world.phase == "overworld"


def test_exit_to_overworld_presses_b_to_close_dialog_in_overworld(stage: Any) -> None:
    """野外弹着对话框（小地图还在）：不能当成已经回到野外，要按 B 关掉对话框。"""
    world = ExitWorld(stage, "dialog")
    actions.exit_to_overworld(stage.sw)
    assert stage.clicks() == ["B"]
    assert world.phase == "overworld"


def test_exit_to_overworld_closes_picnic_first_when_in_picnic(stage: Any) -> None:
    """在野餐里：先收起野餐（按 Y 出确认框、按 A 回到野外），不按 B。"""
    world = ExitWorld(stage, "picnic")
    actions.exit_to_overworld(stage.sw)
    assert stage.clicks() == ["Y", "A"]
    assert world.phase == "overworld"


def test_exit_to_overworld_raises_after_eight_presses_of_b(stage: Any) -> None:
    """按 B 一直没有反应：按满 8 次 B 之后抛 RuntimeError，不再多按。"""
    ExitWorld(stage, "stuck")
    with pytest.raises(RuntimeError):
        actions.exit_to_overworld(stage.sw)
    assert stage.clicks() == ["B"] * 8


class LateMenu:
    """主菜单：每次按 X 都是开关一次，但生效要等 latency（按键序号 → 延迟秒数，没写的是 0 秒）。

    模拟真机上刚收起野餐时，第一下 X 过了一秒多才生效。
    """

    def __init__(self, stage: Any, latency: dict[int, float], close_after: float | None = None):
        self.stage = stage
        self.latency = latency
        # 菜单打开之后自己关掉的秒数；None 就不自己关
        self.close_after = close_after
        self.pressed = 0
        self.open = False
        self.opened_at = 0.0
        # (生效的时间, 按键序号)
        self.pending: list[tuple[float, int]] = []
        stage.on_click = self.press
        stage.set_verify(is_main_menu=lambda: self.is_open())

    def press(self, button: str) -> None:
        if button != "X":
            return
        self.pending.append(
            (self.stage.clock.now + self.latency.get(self.pressed, 0.0), self.pressed)
        )
        self.pressed += 1

    def is_open(self) -> bool:
        now = self.stage.clock.now
        for at, _ in sorted(p for p in self.pending if p[0] <= now):
            self.open = not self.open
            self.opened_at = at
        self.pending = [p for p in self.pending if p[0] > now]
        if self.open and self.close_after is not None and now - self.opened_at >= self.close_after:
            self.open = False
        return self.open


def test_main_menu_open_presses_again_when_menu_was_closed_by_a_late_first_press(
    stage: Any,
) -> None:
    """第一下 X 过了 1.3 秒才生效，补按的第二下先把菜单打开，第一下又把它关掉：认到菜单 0.6 秒后再看，
    菜单已经关了，就重新按 X，最后菜单是开着的。
    """
    # 两次看画面之间的间隔用 0.1 秒：stage 默认的 0.5 秒太粗，press_until 看到画面的时刻会越过第一下 X
    # 生效的 1.3 秒，补按的第二下按不出来，场景就测不到了
    stage.sw.config.capture_interval = 0.1
    world = LateMenu(stage, {0: 1.3})
    actions.main_menu_open(stage.sw)
    assert world.is_open()
    assert stage.clicks() == ["X", "X", "X"]


def test_main_menu_open_raises_when_menu_keeps_closing_by_itself(stage: Any) -> None:
    """菜单每次打开 0.3 秒就关了：试了 5 轮（按了 5 次 X）之后抛 RuntimeError。"""
    LateMenu(stage, {}, close_after=0.3)
    with pytest.raises(RuntimeError):
        actions.main_menu_open(stage.sw)
    assert stage.clicks() == ["X"] * 5


@pytest.mark.parametrize(
    ("start", "target", "expected"),
    [
        (MenuCursor("row", 0), MenuCursor("row", 3), ["DDOWN"] * 3),
        (MenuCursor("row", 4), MenuCursor("row", 1), ["DUP"] * 3),
        (MenuCursor("party", 0), MenuCursor("party", 2), ["DDOWN"] * 2),
        (MenuCursor("party", 2), MenuCursor("party", 0), ["DUP"] * 2),
        (MenuCursor("row", 2), MenuCursor("paid", 0), ["DDOWN"] * 4),
        (MenuCursor("paid", 0), MenuCursor("row", 0), ["DUP"] * 6),
        (MenuCursor("party", 0), MenuCursor("ride", 0), ["DDOWN"] * 3),
        (MenuCursor("ride", 0), MenuCursor("party", 1), ["DUP"] * 2),
    ],
    ids=[
        "right-down",
        "right-up",
        "party-down",
        "party-up",
        "row-to-paid",
        "paid-to-row",
        "party-to-ride",
        "ride-to-party",
    ],
)
def test_main_menu_move_moves_up_or_down_within_a_column(
    stage: Any, start: MenuCursor, target: MenuCursor, expected: list[str]
) -> None:
    """同一列里：目标在下面就按 DDOWN 一格一格移，在上面就按 DUP；到了就停，不按 A。"""
    world = MenuWorld(stage, start)
    actions.main_menu_move(stage.sw, target)
    assert stage.clicks() == expected
    assert world.cursor == target


def test_main_menu_move_does_not_press_anything_when_already_on_target(stage: Any) -> None:
    """光标已经在目标上：一个键都不按。"""
    MenuWorld(stage, MenuCursor("row", 2))
    actions.main_menu_move(stage.sw, MenuCursor("row", 2))
    assert stage.clicks() == []


@pytest.mark.parametrize(
    ("start", "target", "land", "expected"),
    [
        (MenuCursor("party", 2), MenuCursor("row", 3), "top", ["DRIGHT"] + ["DDOWN"] * 3),
        (MenuCursor("party", 1), MenuCursor("row", 0), "top", ["DRIGHT"]),
        (MenuCursor("row", 4), MenuCursor("party", 0), "top", ["DLEFT"]),
        (MenuCursor("row", 4), MenuCursor("party", 2), "top", ["DLEFT"] + ["DDOWN"] * 2),
        # 换列之后落在和原来同样位置的那一格：不能假定一定落在最上面
        (MenuCursor("party", 2), MenuCursor("row", 3), "same", ["DRIGHT", "DDOWN"]),
        (MenuCursor("row", 4), MenuCursor("party", 0), "same", ["DLEFT"] + ["DUP"] * 3),
    ],
    ids=[
        "party-to-row",
        "party-to-first-row",
        "row-to-party",
        "row-to-lower-party",
        "party-to-row-landing-same-place",
        "row-to-party-landing-same-place",
    ],
)
def test_main_menu_move_switches_column_then_moves_vertically(
    stage: Any, start: MenuCursor, target: MenuCursor, land: str, expected: list[str]
) -> None:
    """目标在另一列：先按 DRIGHT 或 DLEFT 换过去，再看落在哪一格，按上或下移到目标。"""
    world = MenuWorld(stage, start, land=land)
    actions.main_menu_move(stage.sw, target)
    assert stage.clicks() == expected
    assert world.cursor == target


@pytest.mark.parametrize(
    ("start", "target", "land"),
    [
        (MenuCursor("ride", 0), MenuCursor("paid", 0), "top"),
        (MenuCursor("paid", 0), MenuCursor("ride", 0), "top"),
        (MenuCursor("ride", 0), MenuCursor("row", 5), "same"),
        (MenuCursor("paid", 0), MenuCursor("party", 1), "same"),
    ],
    ids=["ride-to-paid", "paid-to-ride", "ride-to-last-row", "paid-to-party"],
)
def test_main_menu_move_reaches_targets_from_ride_and_paid(
    stage: Any, start: MenuCursor, target: MenuCursor, land: str
) -> None:
    """起点或终点是坐骑、付费新增内容（各自只有一格，排在那一列的最后）：也能移到，并且不按 A。"""
    world = MenuWorld(stage, start, land=land)
    actions.main_menu_move(stage.sw, target)
    assert world.cursor == target
    assert "A" not in stage.clicks()


def test_main_menu_move_raises_runtime_error_when_target_party_slot_is_empty(stage: Any) -> None:
    """目标是队伍里没有宝可梦的格子（队伍 3 只，要去第 5 格）：光标停不上去，不能一直按下去，抛 RuntimeError。"""
    world = MenuWorld(stage, MenuCursor("party", 2), party=3)
    with pytest.raises(RuntimeError):
        actions.main_menu_move(stage.sw, MenuCursor("party", 4))
    assert len(stage.clicks()) <= 16
    assert "A" not in stage.clicks()
    assert world.open


def test_main_menu_move_raises_timeout_error_when_menu_is_not_open(stage: Any) -> None:
    """菜单没开（认不出光标在哪）：一个键都不按，等到超时抛 TimeoutError。"""
    stage.set_verify(menu_cursor=lambda: None, is_main_menu=lambda: False)
    with pytest.raises(TimeoutError):
        actions.main_menu_move(stage.sw, MenuCursor("row", 1))
    assert stage.clicks() == []


@pytest.mark.parametrize(
    "target",
    [
        ("row", 6),
        ("row", 9),
        ("row", -1),
        ("party", 6),
        ("party", -1),
        ("ride", 1),
        ("ride", 3),
        ("paid", 1),
    ],
    ids=["row-6", "row-9", "row-minus-1", "party-6", "party-minus-1", "ride-1", "ride-3", "paid-1"],
)
def test_main_menu_move_rejects_positions_that_do_not_exist(
    stage: Any, target: tuple[Any, int]
) -> None:
    """不存在的位置（row 只有 0~5，party 只有 0~5，ride 和 paid 只有 0）：一个键都不按就抛 ValueError，
    报错里写明合法范围。构造 MenuCursor 时就抛也行。
    """
    MenuWorld(stage, MenuCursor("row", 0))
    with pytest.raises(ValueError) as error:
        actions.main_menu_move(stage.sw, MenuCursor(*target))
    assert stage.clicks() == []
    area = target[0]
    upper = "5" if area in ("row", "party") else "0"
    assert area in str(error.value)
    assert upper in str(error.value)
