"""control_switch.games.swsh.lair.screen_readers 里战斗数据的部分：read_team、read_opponent。

素材是 tests/games/swsh/lair/samples/ 下的样本，每个样本是同名的 .png（截图）和 .json（当时内存读到的答案）：
- battle/：战斗菜单（「战斗 / 宝可梦 / 逃走」）出来时的截图。答案是
  {"team": [[name_id, 血量比例], ...四只，第一只是自己], "opponent": 对手的 name_id,
   "num_caught": 这时已抓到几只, "boss": 这一局的首领}。
- moves/：招式菜单出来时的截图。答案是自己四个招式剩的 PP（整数列表）。每张和 battle/ 里的一张是同一场（battle 样本之后最早的那张）。
- battle_transition/：和 battle/ 一样，但是战斗菜单刚出来、左上角的队友面板和自己的血条还在往里滑的画面。
- opponent_list/：战斗菜单上按 Y 打开宝可梦列表之后的截图，答案是 {"opponent": name_id, "type_ids": [...]}。
  同名的 .battle.png 是按 Y 之前的战斗菜单截图（同一场战斗里隔几秒截的），只放对手有同名不同样子的几只。
样本是破解的机器上用 swsh/lair-samples 跑出来的，目录里没有样本时依赖样本的测试一条都不会跑。
"""

import importlib
import json
import logging
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import cv2
import numpy as np
import pytest

from control_switch.device import Devices
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.map import MapNode, Maps
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.team_status import UNKNOWN_POKEMON
from control_switch.settings import build_settings

screen_readers: ModuleType = importlib.import_module(
    "control_switch.games.swsh.lair.screen_readers"
)

SAMPLES_DIR = Path(__file__).parent / "samples"
BATTLE_SAMPLES = sorted((SAMPLES_DIR / "battle").glob("*.png"))
MOVES_SAMPLES = sorted((SAMPLES_DIR / "moves").glob("*.png"))
# 战斗菜单刚出来、面板还在往里滑的画面，不要求读对，要求不读错
TRANSITION_SAMPLES = sorted((SAMPLES_DIR / "battle_transition").glob("*.png"))

# 血量比例和内存的差不超过这个数（血条是按颜色算的比例，有误差）
HP_TOLERANCE = 0.03

# 沿用的血量用一个不可能读出来的值，沿用得对不对一眼就能分出来
KEPT_HP = 0.123
KEPT_NAMES = ["kept-ally-1", "kept-ally-2", "kept-ally-3"]


def answer_of(sample: Path) -> Any:
    """样本里内存读到的答案。"""
    return json.loads(sample.with_suffix(".json").read_text(encoding="utf-8"))


def noise_picture() -> bytes:
    """一张固定种子的随机噪点图：没有图标、没有血条、没有字，什么都读不出。"""
    pixels = np.random.default_rng(0).integers(0, 256, (1080, 1920, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", pixels)
    assert ok
    return encoded.tobytes()


def stage_maps(sw: LairSession, opponent: str) -> Maps | None:
    """路线图上现在这一关（route[current_index]）的属性是这个对手的第一属性：真机上路线图一直知道这一关的属性，
    同名不同样子的对手靠它分。对手是首领（租借表里没有）时返回 None。
    """
    pokemon = sw.data.rental_pokemon().get(opponent)
    if pokemon is None:
        return None
    node: MapNode = {"col": 0, "type": pokemon["type_ids"][0], "encounter": opponent}
    return {
        "type": "2x3",
        "layout": 0,
        "rows": {"1": [node]},
        "route": [[1, 0]],
        "current_index": 0,
    }


def moves_partner(battle_sample: Path) -> Path:
    """同一场战斗的 moves 样本：battle 样本之后最早的那张（真机上先存 battle、紧接着打开招式列表存 moves）。"""
    return next(moves for moves in MOVES_SAMPLES if moves.stem >= battle_sample.stem)


def make_screen_session_with_painted_icon(
    make_screen_session: Callable[[bytes], LairSession], sample: Path, bgr: tuple[int, int, int]
) -> LairSession:
    """屏幕一直是 sample 这张截图、第一个队友的图标框（ally_icons[0]）涂成纯色 bgr 的没破解的机器。"""
    sw = make_screen_session(sample.read_bytes())
    (left, top), (right, bottom) = sw.config.rects.ally_icons[0]
    decoded = cv2.imdecode(np.frombuffer(sample.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    assert decoded is not None
    image = np.asarray(decoded).copy()
    height, width = image.shape[:2]
    image[
        round(top * height) : round(bottom * height), round(left * width) : round(right * width)
    ] = bgr
    ok, encoded = cv2.imencode(".png", image)
    assert ok
    return make_screen_session(encoded.tobytes())


def full_pp(sw: LairSession, name_id: str) -> list[int]:
    """数据文件里这只四个招式的 PP 上限。"""
    return [move.pp for move in sw.data.pokemon_object(name_id).moves]


@pytest.fixture
def noise_session(make_screen_session: Callable[[bytes], LairSession]) -> LairSession:
    """屏幕一直是噪点图的、没破解的机器上的 LairSession。"""
    return make_screen_session(noise_picture())


@pytest.mark.parametrize("sample", BATTLE_SAMPLES, ids=lambda sample: sample.stem)
def test_read_team_names_match_memory_when_screen_is_a_battle_sample(
    make_screen_session: Callable[[bytes], LairSession], sample: Path
) -> None:
    """战斗菜单的样本：读出的四个名字（第一只是 game.team[0]，三个队友按图标认）和内存的一样；
    game.team 里队友的名字是别的，不会因为沿用原来的名字而碰巧对上。
    """
    answer = answer_of(sample)
    expected_names = [name for name, _ in answer["team"]]
    sw = make_screen_session(sample.read_bytes())
    sw.game.team = [(expected_names[0], KEPT_HP), *((name, KEPT_HP) for name in KEPT_NAMES)]
    status = screen_readers.read_team(sw)
    assert [name for name, _ in status.team] == expected_names


@pytest.mark.parametrize("sample", BATTLE_SAMPLES, ids=lambda sample: sample.stem)
def test_read_team_hps_are_within_tolerance_of_memory_when_screen_is_a_battle_sample(
    make_screen_session: Callable[[bytes], LairSession], sample: Path
) -> None:
    """战斗菜单的样本：四只的血量比例和内存的差不超过 0.03（倒下的是 0），不是沿用 game.team 里的值。"""
    answer = answer_of(sample)
    expected_names = [name for name, _ in answer["team"]]
    sw = make_screen_session(sample.read_bytes())
    sw.game.team = [(expected_names[0], KEPT_HP), *((name, KEPT_HP) for name in KEPT_NAMES)]
    status = screen_readers.read_team(sw)
    read_hps = [hp for _, hp in status.team]
    expected_hps = [hp for _, hp in answer["team"]]
    assert read_hps == pytest.approx(expected_hps, abs=HP_TOLERANCE)


@pytest.mark.parametrize("sample", BATTLE_SAMPLES, ids=lambda sample: sample.stem)
def test_read_team_own_pp_matches_memory_after_opening_and_closing_the_move_list(
    make_key_session: Callable[..., LairSession], controller: Any, sample: Path
) -> None:
    """真机上的流程：画面是战斗菜单，按 A 打开招式列表（同一场的 moves 样本）读 PP，按 B 回到战斗菜单。
    读出的自己四个招式的 PP 和内存的一样，按过 A，最后按的键是 B。
    """
    moves = moves_partner(sample)
    sw = make_key_session(sample.read_bytes(), {"A": moves.read_bytes()})
    first_name = answer_of(sample)["team"][0][0]
    sw.game.team = [(first_name, 1.0), *((name, 1.0) for name in KEPT_NAMES)]
    assert screen_readers.read_team(sw).own_pp == answer_of(moves)
    assert "A" in controller.pressed
    assert controller.pressed[-1] == "B"


@pytest.mark.parametrize("sample", TRANSITION_SAMPLES, ids=lambda sample: sample.stem)
def test_read_team_does_not_record_a_wrong_hp_when_panels_are_still_sliding_in(
    make_screen_session: Callable[[bytes], LairSession], sample: Path
) -> None:
    """战斗菜单刚出来、左上角的队友面板和左下角自己的血条还在往里滑的画面（屏幕一直是这张）：
    每只的血量要么读对（和内存差不超过 0.03），要么读不出沿用 game.team 里原来的 0.123；
    不能是错的值，也不能把没画出来的队友框当成倒下记 0。
    """
    answer = answer_of(sample)
    names = [name for name, _ in answer["team"]]
    sw = make_screen_session(sample.read_bytes())
    sw.game.team = [(names[0], KEPT_HP), *((name, KEPT_HP) for name in KEPT_NAMES)]
    status = screen_readers.read_team(sw)
    for (_, read_hp), (_, memory_hp) in zip(status.team, answer["team"], strict=True):
        assert read_hp == KEPT_HP or read_hp == pytest.approx(memory_hp, abs=HP_TOLERANCE)


def test_read_team_marks_ally_as_fallen_when_icon_box_is_painted_with_the_fallen_color(
    make_screen_session: Callable[[bytes], LairSession], caplog: pytest.LogCaptureFixture
) -> None:
    """第一个队友的图标框涂成上游判断倒下用的颜色（RGB 比例 0、0.39、0.61，偏蓝的纯色）：
    这个队友是 (game.team 里原来的名字, 0.0)，没有「认不出」的警告；另外两个队友照常认。
    """
    sample = BATTLE_SAMPLES[0]
    names = [name for name, _ in answer_of(sample)["team"]]
    fallen_bgr = (round(0.61 * 255), round(0.39 * 255), 0)
    sw = make_screen_session_with_painted_icon(make_screen_session, sample, fallen_bgr)
    sw.game.team = [(names[0], KEPT_HP), *((name, KEPT_HP) for name in KEPT_NAMES)]
    with caplog.at_level(logging.WARNING):
        status = screen_readers.read_team(sw)
    assert status.team[1] == (KEPT_NAMES[0], 0.0)
    assert [name for name, _ in status.team[2:]] == names[2:]
    assert not [record for record in caplog.records if "认不出" in record.getMessage()]


@pytest.mark.parametrize(
    "sample", [*BATTLE_SAMPLES, *TRANSITION_SAMPLES], ids=lambda sample: sample.stem
)
def test_read_opponent_matches_memory_when_screen_is_a_battle_sample(
    make_key_session: Callable[..., LairSession], sample: Path
) -> None:
    """战斗菜单的样本：读出的对手和内存的一样（第 4 场是这一局的首领）；同名不同样子的也分得出来。"""
    answer = answer_of(sample)
    list_sample = LIST_FOR_BATTLE_SAMPLE.get(sample.stem)
    list_picture = SAMPLES_DIR / "opponent_list" / f"{list_sample}.png" if list_sample else sample
    sw = make_key_session(sample.read_bytes(), {"Y": list_picture.read_bytes()})
    sw.game.num_caught = answer["num_caught"]
    sw.game.boss = answer["boss"]
    sw.game.maps = stage_maps(sw, answer["opponent"])
    assert screen_readers.read_opponent(sw) == answer["opponent"]


@pytest.mark.parametrize("sample", BATTLE_SAMPLES, ids=lambda sample: sample.stem)
def test_read_team_reads_own_name_from_screen_when_own_is_unknown(
    make_screen_session: Callable[[bytes], LairSession], sample: Path
) -> None:
    """自己是谁不知道（game.team[0] 是 UNKNOWN_POKEMON，比如研究员换了之后）：读左下角的名字，
    read_team 返回的第一只是样本答案里自己那只；
    同名不同样子的（左下角的名字分不出）至少名字要对。
    """
    answer = answer_of(sample)
    expected_names = [name for name, _ in answer["team"]]
    sw = make_screen_session(sample.read_bytes())
    sw.game.team = [(UNKNOWN_POKEMON, KEPT_HP), *((name, KEPT_HP) for name in KEPT_NAMES)]
    status = screen_readers.read_team(sw)
    own = status.team[0][0]
    if own != expected_names[0]:
        # 同名不同样子的（比如两种鬃岩狼人）左下角的名字分不出，取第一只并记警告：名字要一样
        language = sw.config.language
        rentals = sw.data.rental_pokemon()
        assert rentals[own]["names"][language] == rentals[expected_names[0]]["names"][language]


def test_read_team_raises_runtime_error_when_own_is_unknown_and_name_cannot_be_read(
    noise_session: LairSession,
) -> None:
    """自己是谁不知道、画面上又读不出左下角的名字（噪点图）：抛 RuntimeError。"""
    noise_session.game.team = [(UNKNOWN_POKEMON, 1.0), *((name, 1.0) for name in KEPT_NAMES)]
    with pytest.raises(RuntimeError):
        screen_readers.read_team(noise_session)


def test_read_team_keeps_old_names_and_hps_and_warns_when_nothing_can_be_read(
    noise_session: LairSession, caplog: pytest.LogCaptureFixture
) -> None:
    """画面上什么都读不出（噪点图）：第一只还是 game.team[0] 的名字，认不出图标的三个队友沿用 game.team 里
    原来的名字，血条读不出的沿用原来的血量，都记了警告。
    """
    noise_session.game.team = [("pangoro", KEPT_HP), *((name, KEPT_HP) for name in KEPT_NAMES)]
    with caplog.at_level(logging.WARNING):
        status = screen_readers.read_team(noise_session)
    assert status.team == [("pangoro", KEPT_HP), *((name, KEPT_HP) for name in KEPT_NAMES)]
    assert [record for record in caplog.records if record.levelno >= logging.WARNING]


def test_read_team_uses_full_pp_from_data_when_pp_cannot_be_read(
    noise_session: LairSession,
) -> None:
    """画面上什么都读不出（噪点图）：自己每个招式的 PP 都当满的，也就是数据文件里 game.team[0] 这只每个招式的 PP 上限。"""
    noise_session.game.team = [("pangoro", 1.0), *((name, 1.0) for name in KEPT_NAMES)]
    assert screen_readers.read_team(noise_session).own_pp == full_pp(noise_session, "pangoro")


def test_read_opponent_raises_runtime_error_when_name_cannot_be_read(
    noise_session: LairSession,
) -> None:
    """画面上什么都读不出（噪点图），不是第 4 场：重读几次之后抛 RuntimeError。"""
    noise_session.game.num_caught = 0
    with pytest.raises(RuntimeError):
        screen_readers.read_opponent(noise_session)


def test_read_opponent_returns_boss_without_reading_screen_in_fourth_battle_when_boss_is_known(
    noise_session: LairSession,
) -> None:
    """第 4 场（num_caught 是 3）首领已知（game.boss）：直接返回首领，画面读不出也不抛错。"""
    noise_session.game.num_caught = 3
    noise_session.game.boss = "yveltal"
    assert screen_readers.read_opponent(noise_session) == "yveltal"


def test_read_opponent_reads_name_in_fourth_battle_when_boss_is_unknown(
    noise_session: LairSession,
) -> None:
    """第 4 场（num_caught 是 3）game.boss 是空字符串（选的是「不指定」，首领还不知道）：不能直接返回首领
    （也不能把算分用的水君当成首领），要去读画面；噪点图读不出，抛 RuntimeError。
    """
    noise_session.game.num_caught = 3
    noise_session.game.boss = ""
    with pytest.raises(RuntimeError):
        screen_readers.read_opponent(noise_session)


# 名字被 NPC 的帽子和脸挡住、OCR 读不出的对手截图：{文件名: 对手的 name_id}（真机 2026-12-06 读不出名字崩溃的那一场）
HARD_NAME_SAMPLES = {"20261206-170223": "scolipede"}


@pytest.mark.parametrize("stem", HARD_NAME_SAMPLES)
def test_read_opponent_recognizes_name_drawn_over_an_npc(
    make_screen_session: Callable[[bytes], LairSession], stem: str
) -> None:
    """对手名字是白字红边「蜈蚣王」，背后正好是 NPC 的帽子和脸，OCR 只认出「主」：
    第 2 场（路线图上这一关是虫属性）read_opponent 要认出 scolipede，不能抛「读不出对手的名字」。
    """
    picture = SAMPLES_DIR / "opponent_unrecognized" / f"{stem}.jpg"
    expected = HARD_NAME_SAMPLES[stem]
    sw = make_screen_session(picture.read_bytes())
    sw.game.num_caught = 1
    sw.game.maps = stage_maps(sw, expected)
    assert screen_readers.read_opponent(sw) == expected


# battle 样本按 Y 之后的列表截图：没有列表样本的 battle 样本，按 Y 之后画面不变
# 20261205-091939 是黑夜鬃岩狼人，两种鬃岩狼人属性一样，路线图分不开；配另一局同一个 seed 同一场的列表样本
LIST_FOR_BATTLE_SAMPLE = {"20261205-091939": "20261205-223748"}
# 列表上的图标灰度几乎一样、分不开的两只（只差颜色）：linoone 和 linoone-galar
INDISTINGUISHABLE_LIST_SAMPLES = {"20261205-232953"}
ALL_LIST_SAMPLES = sorted(
    path
    for path in (SAMPLES_DIR / "opponent_list").glob("*.png")
    if not path.name.endswith(".battle.png")
)
LIST_SAMPLES = [s for s in ALL_LIST_SAMPLES if s.stem not in INDISTINGUISHABLE_LIST_SAMPLES]
HARD_LIST_SAMPLES = [s for s in ALL_LIST_SAMPLES if s.stem in INDISTINGUISHABLE_LIST_SAMPLES]


@pytest.mark.parametrize("sample", LIST_SAMPLES, ids=lambda sample: sample.stem)
def test_read_opponent_tells_same_name_forms_apart_by_icon_on_the_list(
    make_key_session: Callable[..., LairSession],
    controller: Any,
    sample: Path,
) -> None:
    """对手有同名不同样子的几只、也没有路线图可用：战斗菜单上按 Y 打开宝可梦列表，按列表上对手卡片的图标认出
    答案里的那一只（样本里内存读到的），读完按 B 回到战斗菜单（最后按的键是 B）。
    """
    battle = sample.with_suffix(".battle.png")
    sw = make_key_session(battle.read_bytes(), {"Y": sample.read_bytes()})
    assert screen_readers.read_opponent(sw) == answer_of(sample)["opponent"]
    assert "Y" in controller.pressed
    assert controller.pressed[-1] == "B"


@pytest.mark.parametrize("sample", HARD_LIST_SAMPLES, ids=lambda sample: sample.stem)
def test_read_opponent_warns_and_returns_one_of_the_forms_when_list_icons_look_alike(
    make_key_session: Callable[..., LairSession],
    controller: Any,
    caplog: pytest.LogCaptureFixture,
    sample: Path,
) -> None:
    """同名的几只在列表上的图标灰度几乎一样（linoone 和 linoone-galar 只差颜色）：不抛错，返回其中一只，
    记警告，读完还是按 B 回到了战斗菜单。
    """
    sw = make_key_session(
        sample.with_suffix(".battle.png").read_bytes(), {"Y": sample.read_bytes()}
    )
    with caplog.at_level(logging.WARNING):
        result = screen_readers.read_opponent(sw)
    assert result in {"linoone", "linoone-galar"}
    assert [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert controller.pressed[-1] == "B"


@pytest.fixture
def make_name_session(
    make_screen_session: Callable[[bytes], LairSession], fake_images: Any
) -> Callable[[str], LairSession]:
    """返回一个函数：传入名字区域读到的文字，返回没破解的机器上的 LairSession，屏幕一直是一张假截图，
    对手名字区域（rects.opponent_name）OCR 出来的就是这段文字，别的区域什么都读不出。
    """

    def factory(text: str) -> LairSession:
        picture = fake_images.add(texts={GameConfig.rects.opponent_name: text})
        return make_screen_session(picture)

    return factory


def test_read_opponent_raises_runtime_error_not_key_error_when_fourth_battle_boss_is_unknown(
    make_name_session: Callable[[str], LairSession],
) -> None:
    """第 4 场（num_caught 是 3）首领未知（game.boss 是 None），名字区域读到的「拉帝斯」只是首领表里 latias 的
    名字读错了一个字：读不出最终抛 RuntimeError（约定），不能因为首领不在租借表里抛 KeyError。
    """
    sw = make_name_session("拉帝斯")
    sw.game.num_caught = 3
    sw.game.boss = None  # type: ignore[assignment]
    with pytest.raises(RuntimeError):
        screen_readers.read_opponent(sw)


@pytest.mark.parametrize("text", ["尼多X", "X鱼王"], ids=["nidoran", "king-fish"])
def test_read_opponent_raises_runtime_error_when_misread_name_is_equally_close_to_two_different_names(
    make_name_session: Callable[[str], LairSession], text: str
) -> None:
    """OCR 读错一个字，读到的文字和两个不同的名字一样像（「尼多X」对尼多王、尼多后，「X鱼王」对金鱼王、鲶鱼王）：
    不能当成同名不同样子的两只去比图标或取第一只，读不出，最终抛 RuntimeError。
    """
    sw = make_name_session(text)
    sw.game.num_caught = 0
    with pytest.raises(RuntimeError):
        screen_readers.read_opponent(sw)


def test_read_opponent_does_not_read_white_text_when_name_is_read_directly(
    make_screen_session: Callable[[bytes], LairSession], fake_images: Any
) -> None:
    """名字区域直接就读出了「古空棘鱼」：返回 relicanth，不再用 read_white_text 多读一遍（每帧多花一次 OCR）。"""
    token = fake_images.add(texts={GameConfig.rects.opponent_name: "古空棘鱼"})
    sw = make_screen_session(token)
    sw.game.num_caught = 0
    assert screen_readers.read_opponent(sw) == "relicanth"
    assert fake_images.image(token).white_reads == []


def test_read_team_waits_for_panels_to_finish_sliding_in_before_reading(
    lair_root: Path, make_screen: Callable[..., Any], controller: Any
) -> None:
    """屏幕先是面板还在往里滑的画面（battle_transition 的 190858），之后是同一队画完的战斗菜单（battle 的 083410）：
    读出的名字等于 083410 的答案，血量和答案差不超过 0.03，也就是等面板画完再读，不是直接沿用 game.team 里的旧值
    （旧值是 0.123 和 kept-ally-N）。
    """
    transition = SAMPLES_DIR / "battle_transition" / "20261205-190858.png"
    settled = SAMPLES_DIR / "battle" / "20261205-083410.png"
    answer = answer_of(settled)
    names = [name for name, _ in answer["team"]]
    assert names == [name for name, _ in answer_of(transition)["team"]]
    devices = Devices(
        make_screen([transition.read_bytes(), settled.read_bytes()]), controller, None
    )
    sw = LairSession(build_settings({"memory": "none"}), devices)
    sw.game.team = [(names[0], KEPT_HP), *((name, KEPT_HP) for name in KEPT_NAMES)]
    status = screen_readers.read_team(sw)
    assert [name for name, _ in status.team] == names
    assert [hp for _, hp in status.team] == pytest.approx(
        [hp for _, hp in answer["team"]], abs=HP_TOLERANCE
    )
