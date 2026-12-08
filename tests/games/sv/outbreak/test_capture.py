"""capture 步骤：重启游戏把人放到闪光旁边，进战斗丢球，抓到后存档、改球、再存档，回到 initialize。

游戏用一个画面模型：重启、进游戏、存档换成假的；人在野外的坐标是模型里的一个点，推摇杆让它动
（镜头朝哪边、左右有没有反过来都可以设）；碰到目标就进战斗；战斗里按 X 出球的列表，按 DRIGHT 换球，
按 A 丢出去；丢完过几秒回到野外。存档时刚抓的那只才出现在队伍或盒子里（真机上量的）。
"""

import importlib
import math
import struct
from collections.abc import Callable
from typing import Any

import pytest

from control_switch.games.sv.outbreak.steps import capture

BALL_LIST = ["精灵球", "超级球", "高级球", "究极球", "大师球"]
TARGET_AT = (1554.0, 107.0, -657.0)
CONTACT = 1.5
WALK_SPEED = 8.0


class CatchWorld:
    """进游戏之后的野外、战斗、选球、丢球。

    forward：镜头朝哪边（x、z 平面上的单位向量）；handed：摇杆往右推人是往哪边转（1 和 -1 相反）；
    caught_in：存档时刚抓的那只出现在哪里："party"（队伍的 slot）、"box"（盒子 5 的第 7 格）、None（哪里都没有）；
    contact_at：不管走到哪，进游戏之后这么多秒就算碰到了；battle_never：碰到之后战斗菜单一直不出。
    """

    def __init__(
        self,
        ob: Any,
        ec: int,
        forward: tuple[float, float] = (0.0, 1.0),
        handed: int = 1,
        balls: list[str] | None = None,
        caught_in: str | None = "party",
        party_slot: int = 3,
        contact_at: float | None = None,
        battle_never: bool = False,
    ) -> None:
        self.ob = ob
        self.ec = ec
        self.forward = forward
        self.handed = handed
        self.balls = balls or BALL_LIST
        self.caught_in = caught_in
        self.party_slot = party_slot
        self.contact_at = contact_at
        self.battle_never = battle_never
        self.phase = "title"
        self.pos = [0.0, 0.0, 0.0]
        self.entered_at = 0.0
        self.since = 0.0
        self.ball_index = 0
        self.thrown: str | None = None
        self.saves = 0
        self.start_pos: tuple[float, ...] = ()
        clock = ob.stage.clock
        self.clock = clock
        ob.stage.on_click = self.press
        ob.stage.set_verify(
            is_overworld=lambda: self.now() in ("overworld", "after"),
            is_battle_menu=lambda: self.now() == "battle",
        )
        ob.stub("restart_to_title")
        ob.stub("enter_game", self.enter)
        ob.stub("save_game", self.on_save)
        shot = importlib.import_module("control_switch.actions.capture").ImageChecker
        ob.stage.monkeypatch.setattr(
            shot,
            "read_text",
            lambda _image, _rect, *, label: (
                self.balls[self.ball_index] if self.now() == "balls" else ""
            ),
            raising=False,
        )
        controller = ob.sw.controller
        original_stick = controller.stick

        def stick(side: str, x: int, y: int, hold: float) -> None:
            original_stick(side, x, y, hold)
            self.move(x / controller.STICK_MAX, y / controller.STICK_MAX, hold)

        ob.stage.monkeypatch.setattr(controller, "stick", stick)

    def enter(self) -> None:
        """进游戏：人站在存档里的坐标上。"""
        self.start_pos = ob_floats = self.ob.store.get_floats(self.ob.keys.PLAYER_POSITION)
        self.pos = list(ob_floats)
        self.phase = "overworld"
        self.entered_at = self.clock.now
        self.publish()

    def publish(self) -> None:
        address = self.ob.memory.pointers[tuple(self.ob.sw.config.player_pointer)]
        self.ob.memory.put(address, struct.pack("<3f", *self.pos))

    def now(self) -> str:
        elapsed = self.clock.now - self.since
        if self.phase == "battle_anim" and elapsed >= 1.5 and not self.battle_never:
            self.phase = "battle"
        if self.phase == "throwing" and elapsed >= 8.0:
            self.phase = "after"
        return self.phase

    def move(self, x: float, y: float, hold: float) -> None:
        if self.now() != "overworld":
            return
        angle = self.handed * math.atan2(x, y)
        fx, fz = self.forward
        dx = fx * math.cos(angle) - fz * math.sin(angle)
        dz = fx * math.sin(angle) + fz * math.cos(angle)
        length = min(math.hypot(x, y), 1.0)
        self.pos[0] += dx * length * WALK_SPEED * hold
        self.pos[2] += dz * length * WALK_SPEED * hold
        self.publish()
        near = math.hypot(self.pos[0] - TARGET_AT[0], self.pos[2] - TARGET_AT[2]) < CONTACT
        late = self.contact_at is not None and self.clock.now - self.entered_at >= self.contact_at
        if near or late:
            self.phase = "battle_anim"
            self.since = self.clock.now

    def press(self, button: str) -> None:
        phase = self.now()
        if phase == "battle" and button == "X":
            self.phase = "balls"
        elif phase == "balls" and button == "DRIGHT":
            self.ball_index = (self.ball_index + 1) % len(self.balls)
        elif phase == "balls" and button == "A":
            self.thrown = self.balls[self.ball_index]
            self.phase = "throwing"
            self.since = self.clock.now

    def on_save(self) -> None:
        """存档：刚抓的那只这时才出现在内存里。"""
        self.saves += 1
        if self.saves > 1 or self.thrown is None:
            return
        if self.caught_in == "party":
            self.ob.put_party(self.party_slot, self.ec, "斯魔茶", self.thrown)
        elif self.caught_in == "box":
            self.ob.put_box(5, 6, self.ec, "斯魔茶", self.thrown)


def make_target(
    ob: Any,
    make_pokemon: Callable[..., dict[str, Any]],
    ribbons: str = "稀有证章",
    scale: int = 201,
) -> Any:
    """读出一只闪光斯魔茶（加密常数 4321），当作 scan 记下的目标放进 sw.target。"""
    ob.put_overworld(
        [
            make_pokemon(
                "斯魔茶", shiny=True, ec=4321, ribbons=ribbons, scale=scale, position=TARGET_AT
            )
        ]
    )
    ob.sw.blocks.locate()
    ob.sw.target = ob.sw.blocks.read_overworld()[0]
    return ob.sw.target


@pytest.fixture
def run(ob: Any, make_pokemon: Callable[..., dict[str, Any]]) -> Callable[..., CatchWorld]:
    """返回一个函数：摆好目标和画面模型（参数同 CatchWorld，不含 ob、ec），返回模型。"""

    def factory(**options: Any) -> CatchWorld:
        make_target(ob, make_pokemon, **options.pop("target", {}))
        ob.sw.config.capture_distance = options.pop("distance", ob.sw.config.capture_distance)
        return CatchWorld(ob, 4321, **options)

    return factory


def test_capture_catches_saves_changes_ball_saves_again_and_returns_initialize(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """抓到（刚抓的在队伍里）：重启、进游戏、丢大师球；存档，把球改成究极球，再存档；返回 "initialize"，
    sw.target 清掉。顺序是 重启 → 进游戏 → 存档 → 改球（写内存）→ 再存档。
    """
    world = run()
    assert capture(ob.sw) == "initialize"
    assert ob.sw.target is None
    assert world.thrown == "大师球"
    assert ob.party_ball(3) == "究极球"
    saves = [i for i, entry in enumerate(ob.log) if entry[0] == "save_game"]
    pokes = [i for i, entry in enumerate(ob.log) if entry == ("poke", ob.party_addresses[3], 0x100)]
    assert len(saves) == 2
    assert saves[0] < pokes[0] < saves[1]
    names = [
        entry[0] for entry in ob.log if entry[0] in ("restart_to_title", "enter_game", "save_game")
    ]
    assert names == ["restart_to_title", "enter_game", "save_game", "save_game"]


def test_capture_puts_the_player_next_to_the_target_before_entering_the_game(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """在标题画面把人的坐标改到闪光旁边：x 加 capture_distance、高度加 center_height、z 一样。"""
    world = run()
    capture(ob.sw)
    config = ob.sw.config
    x, y, z = TARGET_AT
    assert world.start_pos == pytest.approx(
        (x + config.capture_distance, y + config.center_height, z), abs=0.01
    )


def test_capture_changes_ball_of_the_one_in_the_box_when_party_is_full(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """队伍满了，刚抓的那只在盒子里（盒子 5 的第 7 格）：改的是它的球，队伍里的别的宝可梦不动，返回 "initialize"。"""
    for slot in range(6):
        ob.put_party(slot, 100 + slot, "百变怪", "精灵球")
    world = run(caught_in="box")
    assert capture(ob.sw) == "initialize"
    assert ob.box_ball(5, 6) == "究极球"
    assert [ob.party_ball(slot) for slot in range(6)] == ["精灵球"] * 6
    assert world.saves == 2


def test_capture_push_has_marks_and_scale_and_the_species(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """抓到之后的推送：文字里有证章的名字、体型的数值、种类，不带图。"""
    run(target={"ribbons": "稀有证章", "scale": 201})
    capture(ob.sw)
    assert len(ob.sent) == 1
    text = ob.sent[0].text
    assert "抓到了" in text
    assert "斯魔茶" in text
    assert "稀有证章" in text
    assert "体型" in text
    assert "201" in text
    assert not ob.sent[0].files


@pytest.mark.parametrize(
    ("ribbons", "scale"),
    [("", 0), ("", 255), ("稀有证章", 128)],
    ids=["smallest", "largest", "marked"],
)
def test_capture_catches_any_shiny_whatever_its_marks_and_scale(
    ob: Any, run: Callable[..., CatchWorld], ribbons: str, scale: int
) -> None:
    """有没有证章、体型多大都照抓：丢球、存档、返回 "initialize"，接着刷，不停下、不计数。"""
    world = run(target={"ribbons": ribbons, "scale": scale})
    assert capture(ob.sw) == "initialize"
    assert world.thrown == "大师球"


def test_capture_picks_the_ball_by_name_then_presses_a(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """球的列表里按 DRIGHT 一个个换，换到大师球（第 5 个）才按 A：X、DRIGHT×4、A，丢出去的就是大师球。"""
    world = run()
    capture(ob.sw)
    clicks = ob.clicks()
    start = clicks.index("X")
    assert clicks[start : start + 6] == ["X", "DRIGHT", "DRIGHT", "DRIGHT", "DRIGHT", "A"]
    assert world.thrown == "大师球"


def test_capture_raises_when_throw_ball_is_not_in_the_list(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """球的列表里（40 个之内）一直没有大师球：不按 A，抛 RuntimeError。"""
    run(balls=["精灵球", "超级球", "高级球"])
    with pytest.raises(RuntimeError, match="大师球"):
        capture(ob.sw)
    assert "A" not in ob.clicks()
    assert ob.clicks().count("DRIGHT") == 40


def test_capture_walks_straight_when_target_is_straight_ahead(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """镜头正对着目标：校准那一下之后，每次都是往前推满（x 是 0、y 是 1），走到碰到为止。"""
    world = run(forward=(-1.0, 0.0), distance=10.0)
    capture(ob.sw)
    sticks = [entry for entry in ob.log if entry[0] == "stick"]
    assert len(sticks) >= 3
    assert all(abs(entry[2]) < 0.01 and entry[3] > 0.99 for entry in sticks)
    assert world.thrown == "大师球"


def test_capture_turns_by_the_angle_between_forward_and_the_target(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """镜头朝 z 正方向、目标在 x 负方向偏后：校准之后第一次推，摇杆的方向是「前」到「目标」的夹角
    （逆时针 atan2(10, -2)，约 101 度）：x 是 sin、y 是 cos。
    """
    run(forward=(0.0, 1.0), distance=10.0)
    capture(ob.sw)
    sticks = [entry for entry in ob.log if entry[0] == "stick"]
    angle = math.atan2(10.0, -2.0)
    assert sticks[0][2:4] == (0.0, 1.0)
    assert sticks[1][2] == pytest.approx(math.sin(angle), abs=0.01)
    assert sticks[1][3] == pytest.approx(math.cos(angle), abs=0.01)


@pytest.mark.parametrize("handed", [1, -1], ids=["normal", "mirrored"])
def test_capture_reaches_the_target_whichever_way_left_and_right_are_turned(
    ob: Any, run: Callable[..., CatchWorld], handed: int
) -> None:
    """摇杆左右和人转的方向反过来（人没有朝想走的方向动）：把夹角反过来，照样走到目标、进战斗、丢出球。
    反过来的那种，摇杆会出现 x 的正负号换了的推法。
    """
    world = run(handed=handed, distance=10.0)
    assert capture(ob.sw) == "initialize"
    assert world.thrown == "大师球"
    xs = [entry[2] for entry in ob.log if entry[0] == "stick" and abs(entry[2]) > 0.05]
    if handed == -1:
        assert any(x > 0 for x in xs) and any(x < 0 for x in xs)
    else:
        assert all(x > 0 for x in xs)


def test_capture_raises_timeout_when_walking_never_ends_in_a_battle(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """走了很久才碰到、碰到之后战斗菜单一直不出：从进游戏开始，总共不能超过 battle_timeout 多一点
    （不能走的上限和等战斗菜单的上限各算一个 battle_timeout）。
    """
    config = ob.sw.config
    run(contact_at=config.battle_timeout - 5, battle_never=True, forward=(0.0, -1.0), distance=40.0)
    start = ob.stage.clock.now
    with pytest.raises(TimeoutError):
        capture(ob.sw)
    allowed = config.title_wait + config.enter_wait + config.battle_timeout + 15
    assert ob.stage.clock.now - start <= allowed


def test_capture_says_scan_must_set_the_target_first(ob: Any) -> None:
    """sw.target 没设就进了这一步：报错里写明要先由 scan 设目标，不是一个空的 AssertionError。"""
    ob.sw.target = None
    with pytest.raises(RuntimeError, match="scan"):
        capture(ob.sw)


def test_capture_without_keep_ball_still_reports_caught_when_it_is_in_the_party(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """keep_ball 空着（不改球）、刚抓的那只在队伍里：返回 "initialize"，球还是丢出去的大师球，推送说抓到了。"""
    ob.sw.config.keep_ball = ""
    run()
    assert capture(ob.sw) == "initialize"
    assert ob.party_ball(3) == "大师球"
    assert any("抓到了" in sent.text for sent in ob.sent)


def test_capture_without_keep_ball_does_not_say_caught_when_it_is_nowhere(
    ob: Any, run: Callable[..., CatchWorld]
) -> None:
    """keep_ball 空着，存档之后队伍和盒子里都没有刚抓的那只（没抓到）：不能推送「抓到了，已经存档」。
    抛 RuntimeError（报错里有「没抓到」），也没有发出「抓到了」。
    """
    ob.sw.config.keep_ball = ""
    run(caught_in=None)
    with pytest.raises(RuntimeError, match="没抓到"):
        capture(ob.sw)
    assert not any("抓到了" in sent.text for sent in ob.sent)


def test_capture_logs_the_scale_of_the_one_it_caught(
    ob: Any, run: Callable[..., CatchWorld], log_messages: list[str]
) -> None:
    """抓到时写的日志里有体型的数值。"""
    run(target={"ribbons": "稀有证章", "scale": 201})
    capture(ob.sw)
    assert any("体型" in line and "201" in line for line in log_messages)
