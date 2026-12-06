"""steps.catch：打赢之后抓宝可梦，普通关再决定要不要换。

没有抓宝可梦界面的截图（logs/keep 里没有），画面判断用假截图（conftest 的 fake_images）：
每张假截图说明各个区域上读到的文字。选好首发和路线之后的状态用 prepare_run 按 seed 算出来
（基准 seed，2x2 的图，路线 (1,1) → (2,2) → (3,1)，第一关的对手是 fraxure），队伍是首发加三个队友。
"""

import importlib
import logging
from collections.abc import Callable, Sequence
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from control_switch.games.swsh.lair import upstream
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.snapshot import Choice

catch_module: ModuleType = importlib.import_module("control_switch.games.swsh.lair.steps.catch")
catch = catch_module.catch
run_plan_module: ModuleType = importlib.import_module("control_switch.games.swsh.lair.run_plan")
readers_module: ModuleType = importlib.import_module("control_switch.games.swsh.lair.readers")

RECTS = GameConfig.rects
SessionFactory = Callable[..., LairSession]
PrepareRun = Callable[..., Any]
ImageFactory = Any

# 第一关抓的对手，队伍（首发 pangoro 加三个队友）
FIRST_OPPONENT = "fraxure"
TEAM = ["pangoro", "maractus", "galvantula", "cofagrigus"]


def plain(images: ImageFactory) -> bytes:
    """什么字也读不到的画面。"""
    return images.add()


def catch_option(images: ImageFactory) -> bytes:
    """「捕捉 / 不捕捉」的菜单。"""
    return images.add(texts={RECTS.catch_option: "捕捉"})


def ball_menu(images: ImageFactory, name: str = "究极球", count: str = "×26") -> bytes:
    """选球界面：「使用」按钮，球名和数量。"""
    return images.add(
        texts={RECTS.ball_use: "使用", RECTS.ball_name: name, RECTS.ball_count: count}
    )


def swap_menu(images: ImageFactory, hps: list[str] | None = None) -> bytes:
    """换不换的界面：第一个选项是「替换」，hps 是队伍血量文字，自上而下，在画面上打乱顺序给。"""
    hps = ["100/100", "80/100", "60/100", "40/100"] if hps is None else hps
    lines = [
        (text, ((0.2, 0.35 + 0.1 * index), (0.3, 0.4 + 0.1 * index)))
        for index, text in enumerate(hps)
    ]
    lines.reverse()
    return images.add(texts={RECTS.swap_options[0]: "替换"}, lines={RECTS.swap_hp: lines})


def black(images: ImageFactory) -> bytes:
    """黑屏。"""
    return images.add(black=True)


def throw_ball(images: ImageFactory, **ball: str) -> list[bytes]:
    """从「捕捉 / 不捕捉」到球扔出去的画面：「捕捉」的菜单、按 A 之后菜单消失、选球界面、按 A 扔球之后选球界面消失。"""
    return [
        catch_option(images),
        plain(images),
        ball_menu(images, **ball),
        plain(images),
    ]


def setup_first_stage(sw: LairSession, prepare_run: PrepareRun) -> None:
    """第一关打完、要抓 fraxure：current_index 是 1，队伍是首发加三个队友，血量满。"""
    prepare_run(sw)
    maps = sw.game.maps
    assert maps is not None
    maps["current_index"] = 1
    sw.game.team = [(name, 1.0) for name in TEAM]
    # 开局算好的选择清掉：这一关按当时的队伍算（换不换由 decide_catch 定，用例可以替换它）
    sw.game.planned = []


def force_decision(monkeypatch: pytest.MonkeyPatch, take: bool) -> None:
    """upstream.decide_catch 换成固定返回 take 的函数（和真的一样可以收血量、命数）。"""

    def decide(
        scorer: upstream.Scorer,
        walker: upstream.Walker,
        hps: Sequence[float] | None = None,
        lives: int = 4,
    ) -> tuple[bool, dict[str, float]]:
        return take, {"不换": 1.0, "换": 2.0}

    monkeypatch.setattr(upstream, "decide_catch", decide)


@pytest.fixture(autouse=True)
def hps_after_battle_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    """readers.read_hps_after_battle 换成原样返回 game.team（打完的血量和这一场开始时一样），
    不去读假内存；测打完的血量的用例自己再换。
    """
    monkeypatch.setattr(readers_module, "read_hps_after_battle", lambda sw: list(sw.game.team))


# ---------------------------------------------------------------- catch：整个步骤


def test_catch_normal_stage_keeps_pokemon_when_decision_is_not_to_swap(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """普通关，按 seed 推出来不换：按过的键是 A（捕捉）、A（扔球）、B（不换），返回 "path"。
    记下的有：抓到 1 只、抓到的是 fraxure、这一关上场的是首发、决定是不换、剩下 25 个究极球。
    """
    sw = make_lair_session([*throw_ball(fake_images), swap_menu(fake_images), black(fake_images)])
    setup_first_stage(sw, prepare_run)
    assert catch(sw) == "path"
    assert controller.pressed == ["A", "A", "B"]
    assert sw.game.num_caught == 1
    assert sw.game.caught == [FIRST_OPPONENT]
    assert sw.game.fielded == ["pangoro"]
    assert sw.game.choices == [False]
    assert sw.game.balls == {"究极球": 25}
    assert sw.game.team[0] == ("pangoro", 1.0)


def test_catch_normal_stage_takes_new_pokemon_when_decision_is_to_swap(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """普通关，决定换（upstream.decide_catch 换成固定返回换）：最后按的是 A，自己这只换成抓到的 fraxure、满血，
    决定记成换。
    """
    force_decision(monkeypatch, True)
    sw = make_lair_session([*throw_ball(fake_images), swap_menu(fake_images), black(fake_images)])
    setup_first_stage(sw, prepare_run)
    assert catch(sw) == "path"
    assert controller.pressed == ["A", "A", "A"]
    assert sw.game.team[0] == (FIRST_OPPONENT, 1.0)
    assert sw.game.choices == [True]


def test_catch_with_memory_does_not_read_hps_from_swap_screen(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
) -> None:
    """能读内存：换不换的界面上队伍血量四行（80/100 之类）不读，team 里的血量还是在「捕捉 / 不捕捉」界面读到的
    （这里 read_hps_after_battle 原样返回 game.team，全部满血）。
    """
    sw = make_lair_session([*throw_ball(fake_images), swap_menu(fake_images), black(fake_images)])
    setup_first_stage(sw, prepare_run)
    catch(sw)
    assert sw.game.team == [(name, 1.0) for name in TEAM]


def test_catch_decides_after_ball_is_thrown_on_the_swap_screen(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """能读内存：换不换在换不换的界面上才算和判定（不是在「捕捉 / 不捕捉」界面、抓之前）：
    upstream.decide_catch 被调用的那一刻，已经按过 A（捕捉）、A（扔球）两个键，还没按选换或不换的键。
    """
    pressed_at_decision: list[int] = []

    def decide(
        scorer: upstream.Scorer,
        walker: upstream.Walker,
        hps: Sequence[float] | None = None,
        lives: int = 4,
    ) -> tuple[bool, dict[str, float]]:
        pressed_at_decision.append(len(controller.pressed))
        return False, {"不换": 2.0, "换": 1.0}

    sw = make_lair_session([*throw_ball(fake_images), swap_menu(fake_images), black(fake_images)])
    setup_first_stage(sw, prepare_run)
    monkeypatch.setattr(upstream, "decide_catch", decide)
    catch(sw)
    assert pressed_at_decision
    assert set(pressed_at_decision) == {2}


def test_catch_with_memory_and_seed_decides_by_seed_not_by_screen(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """has_memory 是 True（有 seed）：换不换走按 seed 的 upstream.decide_catch，不走按画面的 upstream.decide_catch_now。"""

    def forbid(*args: object, **kwargs: object) -> object:
        raise AssertionError("有 seed 不该走按画面的算法")

    force_decision(monkeypatch, True)
    monkeypatch.setattr(upstream, "decide_catch_now", forbid, raising=False)
    sw = make_lair_session([*throw_ball(fake_images), swap_menu(fake_images), black(fake_images)])
    setup_first_stage(sw, prepare_run)
    catch(sw)
    assert controller.pressed == ["A", "A", "A"]


@pytest.mark.parametrize(
    "hps", [["100/100", "80/100", "60/100"], ["100/100", "80/0", "60/100", "40/100"]]
)
def test_catch_keeps_team_hp_when_swap_screen_hp_is_unreadable(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    hps: list[str],
) -> None:
    """血量文字只读到 3 行，或者有一行最大血量是 0：队伍的血量不更新，还是原来的。"""
    sw = make_lair_session(
        [
            *throw_ball(fake_images),
            swap_menu(fake_images, hps),
            plain(fake_images),
            black(fake_images),
        ]
    )
    setup_first_stage(sw, prepare_run)
    sw.game.team = [(name, 0.5) for name in TEAM]
    catch(sw)
    assert sw.game.team == [(name, 0.5) for name in TEAM]


def test_catch_boss_throws_legendary_ball_and_returns_select_pokemon(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """第 4 只（首领）：找的是 legendary_ball（大师球，不是 base_ball），按过的键是 A、A，没有换不换，
    返回 "select_pokemon"；抓到的名单里加上首领，抓到 4 只。
    """
    monkeypatch.setattr(GameConfig, "base_ball", "超级球")
    monkeypatch.setattr(GameConfig, "legendary_ball", "大师球")
    sw = make_lair_session(throw_ball(fake_images, name="大师球", count="×3"))
    prepare_run(sw)
    sw.game.num_caught = 3
    assert catch(sw) == "select_pokemon"
    assert controller.pressed == ["A", "A"]
    assert sw.game.caught == [sw.game.boss]
    assert sw.game.num_caught == 4
    assert sw.game.balls == {"大师球": 2}
    assert "tapu-lele" in sw.config.game_state_file.read_text(encoding="utf-8")


# ---------------------------------------------------------------- catch：打完的血量


def record_decision_hps(monkeypatch: pytest.MonkeyPatch) -> list[list[float]]:
    """upstream.decide_catch 换成记下收到的血量、固定返回不换的函数，返回记下的列表。"""
    received: list[list[float]] = []

    def decide(
        scorer: upstream.Scorer,
        walker: upstream.Walker,
        hps: Sequence[float] | None = None,
        lives: int = 4,
    ) -> tuple[bool, dict[str, float]]:
        received.append(list(hps or []))
        return False, {"不换": 2.0, "换": 1.0}

    monkeypatch.setattr(upstream, "decide_catch", decide)
    return received


def test_catch_decides_with_hps_read_after_battle(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """普通关：在「捕捉 / 不捕捉」的界面上读打完的血量写进 game.team，换不换按它算（不是这一场开始时的满血）。"""
    after = [("pangoro", 0.3), ("maractus", 1.0), ("galvantula", 0.5), ("cofagrigus", 1.0)]
    monkeypatch.setattr(readers_module, "read_hps_after_battle", lambda sw: list(after))
    sw = make_lair_session(
        [*throw_ball(fake_images), swap_menu(fake_images, ["1/1"]), black(fake_images)]
    )
    setup_first_stage(sw, prepare_run)
    # 开局算整局的选择时也会调 decide_catch，要等开局算完再换成记录函数
    received = record_decision_hps(monkeypatch)
    catch(sw)
    # 重算后面的选择时也会调 decide_catch，但不带血量（记成 []），只看带血量的那一次
    assert [hps for hps in received if hps] == [[0.3, 1.0, 0.5, 1.0]]
    assert sw.game.team == after


def test_catch_keeps_battle_start_hps_and_warns_when_hps_after_battle_cannot_be_read(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """打完的血量读不出来（RuntimeError）：写警告，换不换按这一场开始时读到的血量算，照常抓、照常走完。"""
    caplog.set_level(logging.DEBUG)

    def fail(sw: LairSession) -> list[tuple[str, float]]:
        raise RuntimeError("战斗数据里的种类是 0")

    monkeypatch.setattr(readers_module, "read_hps_after_battle", fail)
    sw = make_lair_session(
        [*throw_ball(fake_images), swap_menu(fake_images, ["1/1"]), black(fake_images)]
    )
    setup_first_stage(sw, prepare_run)
    # 开局算整局的选择时也会调 decide_catch，要等开局算完再换成记录函数
    received = record_decision_hps(monkeypatch)
    sw.game.team = [(name, 0.5) for name in TEAM]
    assert catch(sw) == "path"
    # 重算后面的选择时也会调 decide_catch，但不带血量（记成 []），只看带血量的那一次
    assert [hps for hps in received if hps] == [[0.5, 0.5, 0.5, 0.5]]
    assert any(
        "打完的血量没读出来，用这一场开始时的" in message and "种类是 0" in message
        for message in logged_messages(caplog)
    )


def test_catch_boss_does_not_read_hps_after_battle(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """首领：抓完这一局就结束，不读打完的血量。"""

    def forbid(sw: LairSession) -> list[tuple[str, float]]:
        raise AssertionError("首领不该读打完的血量")

    monkeypatch.setattr(readers_module, "read_hps_after_battle", forbid)
    sw = make_lair_session(throw_ball(fake_images))
    prepare_run(sw)
    sw.game.num_caught = 3
    assert catch(sw) == "select_pokemon"


# ---------------------------------------------------------------- catch：抛错和超时


def test_catch_raises_timeout_error_when_catch_menu_never_appears(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
) -> None:
    """「捕捉 / 不捕捉」一直不出现：抛 TimeoutError，报错里有「捕捉」。"""
    sw = make_lair_session([plain(fake_images)])
    setup_first_stage(sw, prepare_run)
    with pytest.raises(TimeoutError, match="「捕捉 / 不捕捉」"):
        catch(sw)


def test_catch_raises_timeout_error_when_catch_menu_never_disappears(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """按 A 之后「捕捉」一直不消失：抛 TimeoutError，报错里有「「捕捉」消失」，按的都是 A。"""
    sw = make_lair_session([catch_option(fake_images)])
    setup_first_stage(sw, prepare_run)
    with pytest.raises(TimeoutError, match="「捕捉」消失"):
        catch(sw)
    assert set(controller.pressed) == {"A"}


def test_catch_raises_timeout_error_when_ball_menu_never_appears(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
) -> None:
    """「捕捉」消失之后选球界面一直不出现：抛 TimeoutError，报错里有「选球界面」。"""
    sw = make_lair_session([catch_option(fake_images), plain(fake_images)])
    setup_first_stage(sw, prepare_run)
    with pytest.raises(TimeoutError, match="选球界面"):
        catch(sw)


def test_catch_raises_timeout_error_when_ball_menu_never_disappears(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
) -> None:
    """按 A 扔球之后球名一直读得到：抛 TimeoutError，报错里有「扔出球，选球界面消失」。"""
    sw = make_lair_session([catch_option(fake_images), plain(fake_images), ball_menu(fake_images)])
    setup_first_stage(sw, prepare_run)
    with pytest.raises(TimeoutError, match="扔出球，选球界面消失"):
        catch(sw)


def test_catch_raises_timeout_error_when_swap_screen_never_appears(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
) -> None:
    """球扔出去之后换不换的界面一直不出现：抛 TimeoutError，报错里有「换不换的界面」。"""
    sw = make_lair_session([*throw_ball(fake_images), plain(fake_images)])
    setup_first_stage(sw, prepare_run)
    with pytest.raises(TimeoutError, match="换不换的界面"):
        catch(sw)


def test_catch_raises_timeout_error_when_screen_never_turns_black_after_swap_choice(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """选了换或不换之后画面一直不变黑：抛 TimeoutError，报错里有「换不换之后的黑屏」，之后按的都是 B（不换）。"""
    sw = make_lair_session([*throw_ball(fake_images), swap_menu(fake_images), plain(fake_images)])
    setup_first_stage(sw, prepare_run)
    with pytest.raises(TimeoutError, match="换不换之后的黑屏"):
        catch(sw)
    assert set(controller.pressed[2:]) == {"B"}


# ---------------------------------------------------------------- 选球


def test_catch_moves_ball_cursor_left_until_wanted_ball_is_shown(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """选球界面上一开始是超级球：按 DLEFT 一次换成究极球就停，再按 A 扔球；按过的键是 A、DLEFT、A、B。"""
    sw = make_lair_session(
        [
            catch_option(fake_images),
            plain(fake_images),
            ball_menu(fake_images, "超级球", "×5"),
            ball_menu(fake_images, "究极球", "×26"),
            plain(fake_images),
            swap_menu(fake_images),
            black(fake_images),
        ]
    )
    setup_first_stage(sw, prepare_run)
    catch(sw)
    assert controller.pressed == ["A", "DLEFT", "A", "B"]
    assert sw.game.balls == {"究极球": 25}


def test_catch_throws_selected_ball_when_wanted_ball_is_not_found_after_30_turns(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """翻了 30 下也没有究极球：日志里有警告，扔的是现在选中的球（第 30 下之后又回到超级球），数量记在那种球的名下，
    按了 30 次 DLEFT，最后按 A 扔球。
    """
    caplog.set_level(logging.DEBUG)
    names = ["超级球", "高级球"]
    frames = [catch_option(fake_images), plain(fake_images)]
    # 球名一开始是超级球；每按一次 DLEFT 换成另一种，按满 30 次又回到超级球
    frames.append(ball_menu(fake_images, names[0], "×7"))
    for index in range(30):
        frames.append(ball_menu(fake_images, names[(index + 1) % 2], "×7"))
    frames += [plain(fake_images), swap_menu(fake_images), black(fake_images)]
    sw = make_lair_session(frames)
    setup_first_stage(sw, prepare_run)
    catch(sw)
    assert controller.pressed.count("DLEFT") == 30
    assert controller.pressed[-2:] == ["A", "B"]
    assert any(
        "翻了 30 下也没找到究极球，扔现在选中的超级球" in r.getMessage() for r in caplog.records
    )
    assert sw.game.balls == {"超级球": 6}


# ---------------------------------------------------------------- _decide


def fake_walker(events: list[str], opponents: list[str], caught: int = 0) -> Any:
    """只有 _decide 用到的东西：next_event 按 index 取事件，opponents、caught、index。"""
    walker = SimpleNamespace(index=0, opponents=opponents, caught=caught)
    walker.next_event = lambda: events[walker.index] if walker.index < len(events) else "catch"
    return walker


def test_decide_returns_false_and_records_choice_when_walker_now_is_none(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """walker_now 返回 None（算不出来）：_decide 返回 False，决定记成不换，日志里有警告。"""
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    setup_first_stage(sw, prepare_run)
    monkeypatch.setattr(run_plan_module, "walker_now", lambda sw: None)
    assert catch_module._decide(sw) is False
    assert sw.game.choices == [False]
    assert any("队伍会怎么变没算出来" in record.getMessage() for record in caplog.records)


def test_decide_skips_scientists_that_were_not_met(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """路线上记着两个研究员、实际没遇到就走到了这一关：walker.index 往后推了两格，每个都记一条警告，
    决定按 upstream.decide_catch 的结果记下。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    setup_first_stage(sw, prepare_run)
    walker = fake_walker(["scientist", "scientist", "catch"], [FIRST_OPPONENT])
    monkeypatch.setattr(run_plan_module, "walker_now", lambda sw: (object(), walker))
    sw.game.planned = [("catch", True)]
    assert catch_module._decide(sw) is True
    assert walker.index == 2
    messages = [record.getMessage() for record in caplog.records]
    assert sum("路线上记着的研究员没遇到" in message for message in messages) == 2
    assert sw.game.choices == [True]


def test_decide_only_warns_when_actual_opponent_differs_from_seed(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """按 seed 推的对手和实际的对手对不上：只记一条警告（写明两边的名字），照常决定，不抛错。"""
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    setup_first_stage(sw, prepare_run)
    walker = fake_walker([], ["别的宝可梦"])
    monkeypatch.setattr(run_plan_module, "walker_now", lambda sw: (object(), walker))
    sw.game.planned = [("catch", False)]
    assert catch_module._decide(sw) is False
    messages = [record.getMessage() for record in caplog.records]
    assert any(
        f"按 seed 推的这一只是 别的宝可梦，实际是 {FIRST_OPPONENT}" in message
        for message in messages
    )
    assert any("按开局算好的不换" in message for message in messages)


def test_decide_with_real_walker_decides_not_to_swap_for_first_stage(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """用真的 walker（不替换 walker_now 和 decide_catch）：基准 seed 第一关，改动前的代码算出来是
    不换，日志里是「fraxure：抓了不换 7.97，抓了换 7.71」。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    setup_first_stage(sw, prepare_run)
    assert catch_module._decide(sw) is False
    assert any(
        "fraxure：抓了不换 7.97，抓了换 7.71" in record.getMessage() for record in caplog.records
    )


# ---------------------------------------------------------------- _decide：照开局算好的做

# 路线 (1,1) → (2,3) → (3,1)：第一关抓完之后路上有个研究员
SCIENTIST_ROUTE = [[0, 0], [1, 1], [2, 3], [3, 1], [4, 0]]
# 第一关抓了不换之后的队伍（第 4 格被队友拿走了 fraxure）
TEAM_AFTER_FIRST = ["pangoro", "maractus", "galvantula", "fraxure"]


def fail_if_called(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("不该重算")


def forbid_recalculation(monkeypatch: pytest.MonkeyPatch) -> None:
    """upstream.decide_catch、upstream.plan_choices 换成一调用就报错的函数：用来确认照开局算好的做、没有重算。"""
    monkeypatch.setattr(upstream, "decide_catch", fail_if_called)
    monkeypatch.setattr(upstream, "plan_choices", fail_if_called)


def at_catch(
    sw: LairSession,
    prepare_run: PrepareRun,
    *,
    route: list[list[int]] | None = None,
    index: int = 1,
    choices: list[bool] | None = None,
    team: list[str] | None = None,
    hps: list[float] | None = None,
    planned: list[Choice] | None = None,
    faints: list[int] | None = None,
) -> None:
    """选好首发和路线，走到第 index 个节点打完要抓：已经做过的决定是 choices，队伍名字是 team、血量是 hps（默认满血），
    这一局已经倒下的次数是 faints，开局算好的选择是 planned。
    """
    prepare_run(sw)
    maps = sw.game.maps
    assert maps is not None
    if route is not None:
        maps["route"] = route
    maps["current_index"] = index
    sw.game.choices = list(choices or [])
    names = team or TEAM
    sw.game.team = list(zip(names, hps or [1.0] * 4, strict=True))
    sw.game.planned = list(planned or [])
    sw.game.faints = list(faints or [])


def logged_messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records]


@pytest.mark.parametrize(
    ("take", "text"), [(True, "fraxure：按开局算好的换"), (False, "fraxure：按开局算好的不换")]
)
def test_decide_uses_planned_catch_choice_without_recalculating_when_hp_is_full(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    take: bool,
    text: str,
) -> None:
    """这一项是 ("catch", take)、队伍全部满血、命数没少：照用 take（这里故意给和现算不一样的 换），不调
    decide_catch 和 plan_choices，决定记进 choices，planned 不变，日志是「fraxure：按开局算好的换 / 不换」。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    planned: list[Choice] = [("catch", take), ("catch", False), ("catch", False)]
    at_catch(sw, prepare_run, planned=planned)
    forbid_recalculation(monkeypatch)
    assert catch_module._decide(sw) is take
    assert sw.game.choices == [take]
    assert sw.game.planned == planned
    assert any(text in message for message in logged_messages(caplog))


def test_decide_recalculates_from_now_when_planned_item_is_a_scientist(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """抓到时这一项是研究员（路上这一段没有研究员）：日志写明研究员没出现，从现在重算，planned 换成重算的
    （基准 seed 这条路线三关都不换，改动前的代码算出来的），这一次用重算的第一项（不换）。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    at_catch(sw, prepare_run, planned=[("scientist", True), ("catch", True)])
    assert catch_module._decide(sw) is False
    assert sw.game.choices == [False]
    assert sw.game.planned == [("catch", False), ("catch", False), ("catch", False)]
    assert any("研究员" in message for message in logged_messages(caplog))


def test_decide_skips_unmet_scientist_in_recalculation(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """路线上记着第一关之后有个研究员，实际没遇到就走到了第二关抓到：开局算好的这一项是研究员，对不上，
    重算时那个研究员按没有算（Walker 的 index 往后推一格，不用随机数）：planned 里第 1 项留着（第一关的），
    第 2 项起换成重算的两个 catch（不换、不换，改动前的代码算出来的），这一次不换。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    at_catch(
        sw,
        prepare_run,
        route=SCIENTIST_ROUTE,
        index=2,
        choices=[False],
        team=TEAM_AFTER_FIRST,
        planned=[("catch", False), ("scientist", False), ("catch", False), ("catch", False)],
    )
    assert catch_module._decide(sw) is False
    assert sw.game.choices == [False, False]
    assert sw.game.planned == [("catch", False), ("catch", False), ("catch", False)]
    assert any("研究员" in message for message in logged_messages(caplog))


def test_decide_recalculates_when_planned_choices_are_used_up(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """planned 已经用完（只有第一关的一项，现在是第二关）：日志写明，从现在重算（队伍用这一场开始时读到的 game.team），
    planned 是留着的第 1 项加上重算的两个 catch（不换、不换）。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    at_catch(
        sw, prepare_run, index=2, choices=[False], team=TEAM_AFTER_FIRST, planned=[("catch", False)]
    )
    assert catch_module._decide(sw) is False
    assert sw.game.choices == [False, False]
    assert sw.game.planned == [("catch", False), ("catch", False), ("catch", False)]
    assert any("重算" in message for message in logged_messages(caplog))


def test_decide_recalculates_when_planned_is_empty(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """planned 是空的：日志写明从现在重算，planned 换成重算的三项（不换、不换、不换），这一次不换。"""
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    at_catch(sw, prepare_run, planned=[])
    assert catch_module._decide(sw) is False
    assert sw.game.planned == [("catch", False), ("catch", False), ("catch", False)]
    assert any("重算" in message for message in logged_messages(caplog))


# ---------------------------------------------------------------- _decide：血量


def test_decide_logs_hp_and_lives_with_scores(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """抓到时的日志里写出每只的血量和剩几条命：队伍血量 0.43 / 1.0 / 0.57 / 1.0、倒下 1 次（剩 3 条命）。"""
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    at_catch(
        sw,
        prepare_run,
        hps=[0.43, 1.0, 0.57, 1.0],
        faints=[1],
        planned=[("catch", False), ("catch", False), ("catch", False)],
    )
    catch_module._decide(sw)
    assert any(
        "抓了不换" in message
        and "抓了换" in message
        and "0.43 / 1.0 / 0.57 / 1.0" in message
        and "剩 3 条命" in message
        for message in logged_messages(caplog)
    )


def test_decide_keeps_planned_choice_when_recalculating_with_hp_gives_the_same(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """命数少了（倒下 1 次）、队伍满血：用当时的血量和命数重算这一项，结论和开局算的一样（不换），
    照做，planned 不变，日志里没有「按当前血量重算」。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    planned: list[Choice] = [("catch", False), ("catch", False), ("catch", False)]
    at_catch(sw, prepare_run, faints=[1], planned=planned)
    assert catch_module._decide(sw) is False
    assert sw.game.planned == planned
    assert not any("按当前血量重算" in message for message in logged_messages(caplog))


def test_decide_follows_recalculated_choice_and_replans_the_rest_when_hp_changes_it(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """自己只剩 0.1 血、其他满血，开局算好的是不换（满血时抓了不换 7.97、抓了换 7.71）：按当前血量重算，
    换了之后第 1 格是满血的 fraxure，抓了换 7.71、抓了不换 7.15，结论变成换。照重算的做，日志写
    「按当前血量重算，不换改成换」，并且重算后面的选择（后面的仍按满血算：换了之后两关都换，改动前的代码算出来的），
    planned 是 换、换、换。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    at_catch(
        sw,
        prepare_run,
        hps=[0.1, 1.0, 1.0, 1.0],
        planned=[("catch", False), ("catch", False), ("catch", False)],
    )
    assert catch_module._decide(sw) is True
    assert sw.game.choices == [True]
    assert sw.game.planned == [("catch", True), ("catch", True), ("catch", True)]
    assert any("按当前血量重算，不换改成换" in message for message in logged_messages(caplog))


# ---------------------------------------------------------------- walker_now


def test_walker_now_returns_none_when_seed_is_not_known(
    make_lair_session: SessionFactory,
) -> None:
    """存档里还没有 seed（刚开始的状态）：walker_now 返回 None。"""
    sw = make_lair_session()
    assert run_plan_module.walker_now(sw) is None


def test_walker_now_returns_scorer_and_walker_with_default_team(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """已经选好首发和路线、队伍还没读过（team 是空的）：返回 (Scorer, Walker)，队伍是首发加三个队友，
    对手是路线上的三关，一只都没抓。
    """
    sw = make_lair_session()
    prepare_run(sw)
    sw.game.team = []
    found = run_plan_module.walker_now(sw)
    assert found is not None
    scorer, walker = found
    assert isinstance(scorer, upstream.Scorer)
    assert isinstance(walker, upstream.Walker)
    assert walker.team == TEAM
    assert walker.opponents == [FIRST_OPPONENT, "barbaracle", "sneasel"]
    assert walker.caught == 0


def test_walker_now_uses_actual_team_from_game_state(
    make_lair_session: SessionFactory, prepare_run: PrepareRun
) -> None:
    """game.team 里有实际读到的队伍：walker 的队伍换成它（名字按 game.team 的顺序）。"""
    sw = make_lair_session()
    prepare_run(sw)
    sw.game.team = [("cofagrigus", 1.0), ("pangoro", 0.5), ("maractus", 1.0), ("galvantula", 1.0)]
    found = run_plan_module.walker_now(sw)
    assert found is not None
    assert found[1].team == ["cofagrigus", "pangoro", "maractus", "galvantula"]


def test_walker_now_returns_none_and_warns_when_replay_raises(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """推随机数时出异常（候选名单是空的，取首发时 IndexError）：返回 None，日志里有警告，不抛错。"""
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session()
    prepare_run(sw)
    sw.game.candidates = []
    assert run_plan_module.walker_now(sw) is None
    assert any("按 seed 推队伍出错" in record.getMessage() for record in caplog.records)


# ---------------------------------------------------------------- 没破解时看到过的球（screen_readers.read_balls）


def screen_readers_module() -> ModuleType:
    """lair/screen_readers.py 这个模块（用到时才导入，实现没做时只有用到它的用例失败）。"""
    return importlib.import_module("control_switch.games.swsh.lair.screen_readers")


def test_screen_readers_read_balls_has_both_balls_after_catching_with_two_kinds(
    make_lair_session: SessionFactory,
    prepare_run: PrepareRun,
    fake_images: ImageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """普通关用究极球抓一次，首领用大师球抓一次（选球界面上各看到一种）：screen_readers.read_balls(sw)
    的结果是 {究极球: 25, 大师球: 2}（画面上的数量 ×26、×3 各减扔出去的 1 个）。
    """
    monkeypatch.setattr(GameConfig, "base_ball", "究极球")
    monkeypatch.setattr(GameConfig, "legendary_ball", "大师球")
    sw = make_lair_session(
        [
            *throw_ball(fake_images, name="究极球", count="×26"),
            swap_menu(fake_images),
            black(fake_images),
            *throw_ball(fake_images, name="大师球", count="×3"),
        ]
    )
    setup_first_stage(sw, prepare_run)
    catch(sw)
    sw.game.num_caught = 3
    catch(sw)
    assert screen_readers_module().read_balls(sw) == {"究极球": 25, "大师球": 2}
