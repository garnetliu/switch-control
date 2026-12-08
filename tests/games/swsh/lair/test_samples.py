"""control_switch.games.swsh.lair.sample_collector：采样本。

破解的机器跑脚本时，把要看画面的那一刻的截图和内存读到的值存下来，当看画面的标准答案。
SampleCollector 是真的采样本；NoSamples 是空实现（session 里平时放的），什么都不做、不按键、不写文件。
文件存在 runs/samples/swsh-lair/{kind}/{时间}.png，答案存成同名的 .json。
GameConfig.root 指到临时目录（并把当前目录也换过去），不会写进仓库。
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

from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.team_status import TeamStatus
from control_switch.verify import ImageChecker


def samples_module() -> ModuleType:
    """lair/samples.py 这个模块（接口 Samples 和空实现 NoSamples 在这里，用到的时候才导入）。"""
    return importlib.import_module("control_switch.games.swsh.lair.samples")


def collector_module() -> ModuleType:
    """lair/sample_collector.py 这个模块（用到的时候才导入，实现没做时只有用到它的用例失败）。"""
    return importlib.import_module("control_switch.games.swsh.lair.sample_collector")


SessionFactory = Callable[..., LairSession]

SAMPLES_DIR = Path(__file__).parent / "samples"
IMAGES = Path(__file__).resolve().parents[3] / "images"
SELECTION_SCREEN = IMAGES / "选宝可梦的界面-有对话框.jpg"
NO_ORE_PICTURE = IMAGES / "科学家对话-上次途中退出了吧-没有极矿石.jpg"
ORE_PICTURE = min((SAMPLES_DIR / "ore").glob("*.png"))

RENTALS = ["pangoro", "galvantula", "maractus"]
STATUS = TeamStatus(
    team=[("pangoro", 1.0), ("maractus", 0.5), ("galvantula", 0.0), ("cofagrigus", 0.8)],
    own_pp=[10, 9, 8, 7],
)


@pytest.fixture
def samples_root(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """仓库根目录换成临时目录，返回 runs/samples/swsh-lair。"""
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path / "runs" / "samples" / "swsh-lair"


def dark_ratio(data: bytes) -> float:
    """图片左下角对话框区域（Rects.rental_dialog）里亮度不超过 100 的像素占的比例。"""
    decoded = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    assert decoded is not None
    height, width = decoded.shape
    (left, top), (right, bottom) = GameConfig.rects.rental_dialog
    area = decoded[
        round(top * height) : round(bottom * height), round(left * width) : round(right * width)
    ]
    return float((area <= 100).mean())


def only_answer(folder: Path, kind: str) -> Any:
    """{kind} 目录下正好一张 .png，返回同名 .json 里的内容。"""
    (picture,) = (folder / kind).glob("*.png")
    return json.loads(picture.with_suffix(".json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- GameConfig 里没有开关


def test_game_config_has_no_collect_samples() -> None:
    """GameConfig 里没有 collect_samples：采样本不放进配置，用不用在启动时决定。"""
    assert not hasattr(GameConfig, "collect_samples")
    assert "collect_samples" not in vars(GameConfig)


# ---------------------------------------------------------------- 空实现


def test_session_has_no_samples_by_default(make_lair_session: SessionFactory) -> None:
    """LairSession 里的采样本接口默认是空实现 NoSamples，不是 SampleCollector。"""
    sw = make_lair_session()
    assert isinstance(sw.samples, samples_module().NoSamples)
    assert not isinstance(sw.samples, collector_module().SampleCollector)


def test_no_samples_writes_no_file_and_presses_no_key(
    make_key_session: SessionFactory,
    samples_root: Path,
    controller: Any,
) -> None:
    """NoSamples：五个接口都调一遍，什么文件都不写（连目录也不建），一个键都不按（不去开招式列表、宝可梦列表）。"""
    battle = min((SAMPLES_DIR / "battle").glob("*.png")).read_bytes()
    sw = make_key_session(battle, {}, memory=True)
    samples = samples_module().NoSamples()
    samples.note_ore(sw, ImageChecker(ORE_PICTURE.read_bytes()))
    samples.rentals(sw, RENTALS)
    samples.battle_team(sw, STATUS)
    samples.battle_opponent(sw, "fraxure")
    samples.ore(sw, 37)
    assert not samples_root.exists()
    assert controller.pressed == []


# ---------------------------------------------------------------- 真的 SampleCollector：存样本


def test_collector_rentals_writes_picture_and_json_in_rentals_folder(
    make_lair_session: SessionFactory,
    samples_root: Path,
    selection_screen_without_dialog: bytes,
) -> None:
    """rentals：在 rentals 目录下存一张 .png（是当前画面）和同名的 .json（三只的 name_id 列表，顺序不变）。"""
    sw = make_lair_session([selection_screen_without_dialog])
    collector_module().SampleCollector().rentals(sw, RENTALS)
    files = sorted((samples_root / "rentals").iterdir())
    assert [file.suffix for file in files] == [".json", ".png"]
    assert files[0].stem == files[1].stem
    assert json.loads(files[0].read_text(encoding="utf-8")) == RENTALS
    saved = cv2.imread(str(files[1]))
    expected = cv2.imdecode(np.frombuffer(selection_screen_without_dialog, np.uint8), 1)
    assert saved is not None
    assert expected is not None
    assert saved.shape == expected.shape
    assert {path.name for path in samples_root.iterdir()} == {"rentals"}


def test_collector_rentals_picture_is_taken_after_dialog_is_gone(
    make_lair_session: SessionFactory,
    samples_root: Path,
    selection_screen_without_dialog: bytes,
) -> None:
    """先是有对话框的画面、后是对话框消失的画面：存下的 .png 是对话框消失之后的那张
    （左下角对话框区域里暗色像素不到一半），不是有对话框的那张；等对话框消失不按键。
    """
    with_dialog = SELECTION_SCREEN.read_bytes()
    assert dark_ratio(with_dialog) >= 0.5
    sw = make_lair_session([with_dialog, selection_screen_without_dialog])
    collector_module().SampleCollector().rentals(sw, RENTALS)
    (picture,) = (samples_root / "rentals").glob("*.png")
    assert dark_ratio(picture.read_bytes()) < 0.5


def test_collector_ore_saves_the_noted_screen_with_count(
    make_lair_session: SessionFactory, samples_root: Path
) -> None:
    """ore：note_ore 记下一张右上角显示极矿石的截图，ore(sw, 37) 在 ore 目录下存这一张 .png 和同名 .json，
    json 里是整数 37；存了就取走，再调一次 ore 不会重复存。
    """
    sw = make_lair_session([b"blank"])
    samples = collector_module().SampleCollector()
    picture = ORE_PICTURE.read_bytes()
    samples.note_ore(sw, ImageChecker(picture))
    samples.ore(sw, 37)
    assert only_answer(samples_root, "ore") == 37
    (saved,) = (samples_root / "ore").glob("*.png")
    assert cv2.imread(str(saved)) is not None
    samples.ore(sw, 37)
    assert len(list((samples_root / "ore").glob("*.png"))) == 1


def test_collector_ore_saves_nothing_when_no_ore_screen_was_noted(
    make_lair_session: SessionFactory, samples_root: Path
) -> None:
    """对话里没记到显示极矿石的截图（没调 note_ore，或只调了右上角没有极矿石的截图）：ore 不存样本。"""
    sw = make_lair_session([b"blank"])
    samples = collector_module().SampleCollector()
    samples.ore(sw, 37)
    samples.note_ore(sw, ImageChecker(NO_ORE_PICTURE.read_bytes()))
    samples.ore(sw, 37)
    assert not (samples_root / "ore").exists()


def test_collector_battle_team_and_opponent_save_battle_moves_and_opponent_list(
    make_key_session: SessionFactory, samples_root: Path, controller: Any
) -> None:
    """屏幕是真机上的流程（战斗菜单，按 A 是招式列表，按 Y 是宝可梦列表，按 B 回到战斗菜单）：
    battle_team、battle_opponent 之后 runs/samples/swsh-lair/ 下
    - battle/ 正好一张 .png，同名 .json 整个等于 {"team": 四只 [name_id, 血量比例], "opponent": 对手,
      "num_caught": 现在已抓到几只, "boss": 这一局的首领}（队伍读完先存，对手读完补进 opponent）；
    - moves/ 正好一张 .png，同名 .json 是自己四个招式的 PP；
    - opponent_list/ 正好一张 .png，同名 .json 是 {"opponent": 对手, "type_ids": 对手的属性}。
    """
    battle = min((SAMPLES_DIR / "battle").glob("*.png")).read_bytes()
    moves = min((SAMPLES_DIR / "moves").glob("*.png")).read_bytes()
    opponent_list = (SAMPLES_DIR / "opponent_list" / "20261205-223748.png").read_bytes()
    sw = make_key_session(battle, {"A": moves, "Y": opponent_list}, memory=True)
    sw.game.num_caught = 1
    sw.game.boss = "yveltal"
    samples = collector_module().SampleCollector()
    samples.battle_team(sw, STATUS)
    assert only_answer(samples_root, "battle") == {
        "team": [["pangoro", 1.0], ["maractus", 0.5], ["galvantula", 0.0], ["cofagrigus", 0.8]],
        "opponent": None,
        "num_caught": 1,
        "boss": "yveltal",
    }
    samples.battle_opponent(sw, "fraxure")
    assert only_answer(samples_root, "battle") == {
        "team": [["pangoro", 1.0], ["maractus", 0.5], ["galvantula", 0.0], ["cofagrigus", 0.8]],
        "opponent": "fraxure",
        "num_caught": 1,
        "boss": "yveltal",
    }
    assert only_answer(samples_root, "moves") == [10, 9, 8, 7]
    assert only_answer(samples_root, "opponent_list") == {
        "opponent": "fraxure",
        "type_ids": list(sw.data.pokemon_object("fraxure").type_ids),
    }
    assert {path.name for path in samples_root.iterdir()} == {
        "battle",
        "moves",
        "opponent_list",
    }


# ---------------------------------------------------------------- 为了截图多按的键都从 SampleCollector 里发出


def test_collector_presses_a_y_and_b_itself_and_ends_on_battle_screen(
    make_key_session: SessionFactory, samples_root: Path, controller: Any
) -> None:
    """battle_team 按 A 打开招式列表、存 moves 样本后按 B 关掉；battle_opponent 按 Y 打开宝可梦列表、
    存 opponent_list 样本后按 B 关掉：按键顺序是 A、B、Y、B，结束时画面回到战斗菜单。
    """
    battle = min((SAMPLES_DIR / "battle").glob("*.png")).read_bytes()
    moves = min((SAMPLES_DIR / "moves").glob("*.png")).read_bytes()
    opponent_list = (SAMPLES_DIR / "opponent_list" / "20261205-223748.png").read_bytes()
    sw = make_key_session(battle, {"A": moves, "Y": opponent_list}, memory=True)
    samples = collector_module().SampleCollector()
    samples.battle_team(sw, STATUS)
    assert controller.pressed == ["A", "B"]
    assert sw.screen.pixel_peek() == battle
    samples.battle_opponent(sw, "fraxure")
    assert controller.pressed == ["A", "B", "Y", "B"]
    assert sw.screen.pixel_peek() == battle


def test_collector_rentals_and_ore_press_no_key(
    make_lair_session: SessionFactory,
    samples_root: Path,
    controller: Any,
    selection_screen_without_dialog: bytes,
) -> None:
    """rentals、ore 不多按键。"""
    sw = make_lair_session([selection_screen_without_dialog])
    samples = collector_module().SampleCollector()
    samples.note_ore(sw, ImageChecker(ORE_PICTURE.read_bytes()))
    samples.rentals(sw, RENTALS)
    samples.ore(sw, 37)
    assert controller.pressed == []


# ---------------------------------------------------------------- 出错时只记警告，不影响脚本往下跑


def test_collector_module_does_not_reexport_no_samples_or_samples_port() -> None:
    """sample_collector 不再导出 NoSamples、Samples：它们在 lair/samples.py 里，测试和流程从那里取。"""
    assert not hasattr(collector_module(), "NoSamples")
    assert not hasattr(collector_module(), "Samples")


def battle_pictures() -> tuple[bytes, bytes, bytes]:
    """真机上的战斗菜单、招式列表、宝可梦列表三张截图。"""
    return (
        min((SAMPLES_DIR / "battle").glob("*.png")).read_bytes(),
        min((SAMPLES_DIR / "moves").glob("*.png")).read_bytes(),
        (SAMPLES_DIR / "opponent_list" / "20261205-223748.png").read_bytes(),
    )


def test_collector_battle_opponent_without_battle_sample_does_nothing(
    make_key_session: SessionFactory, samples_root: Path, controller: Any
) -> None:
    """还没存过 battle 样本（没调 battle_team）就调 battle_opponent：什么都不做，不按 Y，不建 runs/samples。"""
    battle, moves, opponent_list = battle_pictures()
    sw = make_key_session(battle, {"A": moves, "Y": opponent_list}, memory=True)
    collector_module().SampleCollector().battle_opponent(sw, "fraxure")
    assert controller.pressed == []
    assert not samples_root.exists()


def test_collector_battle_team_off_battle_menu_saves_only_battle_sample(
    make_key_session: SessionFactory,
    samples_root: Path,
    controller: Any,
    selection_screen_without_dialog: bytes,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """画面不是战斗菜单（用选宝可梦界面）：battle 样本照存，不存 moves、没有 moves 目录，不按 A，日志里有「不在战斗菜单上」。"""
    caplog.set_level(logging.WARNING)
    sw = make_key_session(selection_screen_without_dialog, {}, memory=True)
    collector_module().SampleCollector().battle_team(sw, STATUS)
    assert len(list((samples_root / "battle").glob("*.png"))) == 1
    assert not (samples_root / "moves").exists()
    assert controller.pressed == []
    assert "现在不在战斗菜单上" in caplog.text


def test_collector_battle_team_saves_no_moves_when_move_list_does_not_open(
    make_key_session: SessionFactory,
    samples_root: Path,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """按 A 之后画面不变（招式列表没打开）：battle 样本存了，没有 moves 目录，没按过 B，日志里有「招式列表没打开」。"""
    caplog.set_level(logging.WARNING)
    battle, _, _ = battle_pictures()
    sw = make_key_session(battle, {}, memory=True)
    collector_module().SampleCollector().battle_team(sw, STATUS)
    assert len(list((samples_root / "battle").glob("*.png"))) == 1
    assert not (samples_root / "moves").exists()
    assert "A" in controller.pressed
    assert "B" not in controller.pressed
    assert "招式列表没打开" in caplog.text


def test_collector_battle_team_keeps_moves_sample_when_closing_move_list_times_out(
    make_key_session: SessionFactory,
    samples_root: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """按 B 之后还停在招式列表（回不到战斗菜单，关招式列表超时）：battle_team 不往外抛，只记警告，moves 样本照样存着。"""
    caplog.set_level(logging.WARNING)
    battle, moves, _ = battle_pictures()
    sw = make_key_session(battle, {"A": moves, "B": moves}, memory=True)
    collector_module().SampleCollector().battle_team(sw, STATUS)
    assert only_answer(samples_root, "moves") == [10, 9, 8, 7]
    assert any(record.levelno == logging.WARNING for record in caplog.records)
    assert "回到战斗菜单" in caplog.text


def test_collector_battle_opponent_keeps_opponent_when_opponent_list_does_not_open(
    make_key_session: SessionFactory,
    samples_root: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """按 Y 之后画面不变（宝可梦列表没打开）：battle 的 json 里已补上 opponent，没有 opponent_list 目录，日志里有「宝可梦列表没打开」。"""
    caplog.set_level(logging.WARNING)
    battle, moves, _ = battle_pictures()
    sw = make_key_session(battle, {"A": moves}, memory=True)
    samples = collector_module().SampleCollector()
    samples.battle_team(sw, STATUS)
    samples.battle_opponent(sw, "fraxure")
    assert only_answer(samples_root, "battle")["opponent"] == "fraxure"
    assert not (samples_root / "opponent_list").exists()
    assert "宝可梦列表没打开" in caplog.text


def test_collector_battle_opponent_keeps_list_sample_when_closing_opponent_list_times_out(
    make_key_session: SessionFactory,
    samples_root: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """按 B 之后还停在宝可梦列表（关列表超时）：battle_opponent 不往外抛，只记警告，opponent_list 样本照样存着。"""
    caplog.set_level(logging.WARNING)
    battle, moves, opponent_list = battle_pictures()
    sw = make_key_session(battle, {"A": moves, "Y": opponent_list, "B": opponent_list}, memory=True)
    samples = collector_module().SampleCollector()
    samples.battle_team(sw, STATUS)
    caplog.clear()
    samples.battle_opponent(sw, "fraxure")
    assert only_answer(samples_root, "opponent_list")["opponent"] == "fraxure"
    assert any(record.levelno == logging.WARNING for record in caplog.records)
    assert "回到战斗菜单" in caplog.text
