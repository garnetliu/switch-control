"""steps.join 在没破解的机器上（has_memory 是 False）：读路线图再按画面选路线、传说菜单、不读存档里的神兽。

只看公开的结果：按了哪些键、game 里记了什么、读神兽的函数有没有被调。
路线图的帧是 samples/route_map 里 2x2 那一局（20261206-123425）开场镜头的连续帧。
"""

import importlib
import logging
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from control_switch.games.swsh.lair import run_plan, upstream
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.game_data import GameData
from control_switch.games.swsh.lair.screen_readers import RouteMapReader
from control_switch.games.swsh.lair.session import LairSession
from control_switch.types import Rect
from control_switch.verify import ImageChecker

module: ModuleType = importlib.import_module("control_switch.games.swsh.lair.steps.join")
readers: ModuleType = importlib.import_module("control_switch.games.swsh.lair.readers")

RECTS = GameConfig.rects
SessionFactory = Callable[..., LairSession]
SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "route_map" / "20261206-123425"
OPTION_RECT: Rect = ((0.7, 0.5), (0.8, 0.55))


def sample_frames() -> list[bytes]:
    return [path.read_bytes() for path in sorted(SAMPLE.glob("*.jpg"))]


def test_select_path_without_memory_reads_route_map_and_selects_route_by_screen(
    make_lair_session_without_memory: SessionFactory,
    fake_images: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """没破解：开场黑屏结束后是开场镜头的连续帧，最后一帧写着「要走哪条路」：
    game.maps 的类型是画面上的 2x2，route 是 upstream.best_type_path 按读到的每层属性（首领 yveltal）选出来的那条，
    首尾是 [0,0] 和 [4,0]，状态存了盘。
    """
    black = fake_images.add(black=True)
    fork = fake_images.add(texts={RECTS.black_center_line1: "要走哪条路？"})
    sw = make_lair_session_without_memory([black, *sample_frames(), fork])
    # 假时钟每问一次走 1 秒，要给路线图足够长的等待时间
    monkeypatch.setattr(sw.config.wait, "timeout", 10000.0)
    sw.game.boss = "yveltal"
    module._select_path(sw, False)

    reader = RouteMapReader(sw)
    for frame in sample_frames():
        reader.update(ImageChecker(frame))
    seen = reader.result()
    scorer = upstream.Scorer(sw.data, "yveltal")
    path, _ = upstream.best_type_path(scorer, seen.types, "2x2")

    maps = sw.game.maps
    assert maps is not None
    assert maps["type"] == "2x2"
    assert maps["route"] == [[0, 0], *([row, col] for row, col in path), [4, 0]]
    assert sw.game.state_file.exists()
    assert run_plan.scoring_boss(sw) == "yveltal"


def menu_options(*names: str) -> list[tuple[str, Rect]]:
    return [(name, OPTION_RECT) for name in names]


def test_select_target_without_memory_finds_configured_boss_in_legend_menu_by_text(
    make_lair_session_without_memory: SessionFactory,
    fake_images: Any,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
    data: GameData,
) -> None:
    """没破解：读不了 Lair note，传说菜单里（tapu-koko、tapu-lele、xerneas 的中文名和「不指定」）按文字找配置里的首领 tapu-lele（第 2 项）：
    光标在第 1 项，先按 A 打开菜单，按 DDOWN 一次，再按 A，返回 "tapu-lele"。
    """
    caplog.set_level(logging.DEBUG)
    names = [data.boss_pokemon()[boss].name() for boss in ("tapu-koko", "tapu-lele", "xerneas")]
    names.append("不指定")

    def legend(selected: int) -> bytes:
        return fake_images.add(
            texts={RECTS.white_center_line1: "请问您要去找哪个宝可梦呢"},
            menu=(RECTS.menu_search, menu_options(*names)),
            selected=selected,
        )

    lobby = fake_images.add(
        menu=(RECTS.lobby_menu, menu_options("加入", "发起单人挑战！", "返回")), selected=0
    )
    lobby_solo = fake_images.add(
        menu=(RECTS.lobby_menu, menu_options("加入", "发起单人挑战！", "返回")), selected=1
    )
    sw = make_lair_session_without_memory(
        [
            legend(0),
            legend(1),
            legend(1),
            fake_images.add(),
            fake_images.add(black=True),
            lobby,
            lobby_solo,
        ]
    )
    assert module._select_target(sw) == "tapu-lele"
    # 先按 A 打开传说菜单，光标在第 1 项，往下一次到第 2 项，马上按 A 确认
    assert controller.pressed[:3] == ["A", "DDOWN", "A"]


def test_select_target_without_memory_picks_first_menu_item_when_configured_boss_is_not_in_menu(
    make_lair_session_without_memory: SessionFactory,
    fake_images: Any,
    controller: Any,
    caplog: pytest.LogCaptureFixture,
    data: GameData,
) -> None:
    """没破解：传说菜单里（tapu-koko、xerneas 的中文名和「不指定」）没有配置里的首领 tapu-lele：
    改成选菜单第一项，不移光标，按 A 打开菜单后直接按 A 确认，返回 "tapu-koko"，记一条警告。

    防的是：lite 上配置的首领不在这台机器的 Lair note 里，按文字找不到就报错停下（2026-12-06 真机）。
    """
    caplog.set_level(logging.DEBUG)
    bosses = data.boss_pokemon()
    names = [bosses[boss].name() for boss in ("tapu-koko", "xerneas")]
    names.append("不指定")
    legend = fake_images.add(
        texts={RECTS.white_center_line1: "请问您要去找哪个宝可梦呢"},
        menu=(RECTS.menu_search, menu_options(*names)),
        selected=0,
    )
    lobby = fake_images.add(
        menu=(RECTS.lobby_menu, menu_options("加入", "发起单人挑战！", "返回")), selected=0
    )
    lobby_solo = fake_images.add(
        menu=(RECTS.lobby_menu, menu_options("加入", "发起单人挑战！", "返回")), selected=1
    )
    sw = make_lair_session_without_memory(
        [legend, fake_images.add(), fake_images.add(black=True), lobby, lobby_solo]
    )
    assert module._select_target(sw) == "tapu-koko"
    assert controller.pressed[:2] == ["A", "A"]
    assert f"改成刷「{bosses['tapu-koko'].name()}」" in caplog.text


def test_read_legends_without_memory_does_not_read_saved_legends(
    make_lair_session_without_memory: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """没破解：_read_legends 不调 readers.read_legends（读不了存档），配置里的神兽名单不变。"""

    def forbid(sw: object) -> object:
        raise AssertionError("没破解不能读存档里的神兽")

    monkeypatch.setattr(readers, "read_legends", forbid)
    sw = make_lair_session_without_memory()
    caught = tuple(sw.config.lair_caught)
    module._read_legends(sw)
    assert tuple(sw.config.lair_caught) == caught


IMAGES = Path(__file__).resolve().parents[4] / "images"


@pytest.mark.parametrize(
    ("name", "drawn"),
    [("传说菜单-采集卡-半透明", False), ("传说菜单-采集卡-画完", True)],
)
def test_legend_menu_drawn_only_when_first_item_is_highlighted(name: str, drawn: bool) -> None:
    """传说菜单画完没有：采集卡连着截到的两帧（1920×1080，图上的红框是存截图时画的），前一帧菜单还是半透明的、
    位置没到位，四项的字都读得出来，不算画完；后一帧光标在第 1 项上，才算画完。
    真机上拿前一帧的选项位置去认光标，多按了一次下，选成了第 2 项。
    """
    sw = SimpleNamespace(config=GameConfig())
    image = ImageChecker((IMAGES / f"{name}.jpg").read_bytes())
    assert module._legend_menu_drawn(sw, image) is drawn
