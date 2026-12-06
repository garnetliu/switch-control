"""control_switch.games.swsh.lair.screen_readers 里的 RouteMapReader：没有 seed 时看开场镜头的画面读路线图。

素材是 tests/images/地图类型-2x2、2x3、3x2 三张真机截图（单帧）。期望值是看图定的（属性都是画面上的标签）：
- 2x2：第 2 层从左到右 飞行、钢、格斗、电；第 1 层从左到右 火、格斗。
- 2x3：第 2 层 地面、龙、格斗、飞行；第 1 层 草、毒。
- 3x2：第 2 层 一般、虫、电、毒；第 1 层在画面最底下被截断了，看不全，单帧里不断言。
三张图都只拍到第 1、2 层。第 3 层和首领的属性、3x2 的第 1 层，用下面的连续帧样本测。

连续帧样本在 samples/route_map/：每个目录是一局开场镜头往上移动时截的连续帧（每隔一帧取一张，JPEG，
原来每帧 600KB 的 PNG，一局 180 多帧太大），加 answer.json：{type, rows: {"1": [[属性…]…], "2": …, "3": …}, boss: [首领属性], boss_name}。
rows 里每个节点是一个属性列表（画面上一个标签只标其中一个属性，读到的在列表里就算对）；boss 同理。
2x3 有三个目录（不同的图）、3x2 和 2x2 各一个。starter_screen.jpg 是选宝可梦界面，开场镜头前的画面。
"""

import json
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.game_data import GameData
from control_switch.games.swsh.lair.screen_readers import RouteMapReader, ScreenMap
from control_switch.verify import ImageChecker

IMAGES = Path(__file__).resolve().parents[3] / "images"

SECOND_ROW = {
    "2x2": ["flying", "steel", "fighting", "electric"],
    "2x3": ["ground", "dragon", "fighting", "flying"],
    "3x2": ["normal", "bug", "electric", "poison"],
}
FIRST_ROW = {"2x2": ["fire", "fighting"], "2x3": ["grass", "poison"]}


def load_image(name: str) -> ImageChecker:
    return ImageChecker((IMAGES / f"{name}.jpg").read_bytes())


def make_reader(data: GameData) -> RouteMapReader:
    sw = SimpleNamespace(config=GameConfig(), data=data, game=SimpleNamespace(maps=None))
    return RouteMapReader(cast(Any, sw))


@pytest.mark.parametrize("map_type", ["2x2", "2x3", "3x2"])
def test_update_returns_map_type_of_screenshot(data: GameData, map_type: str) -> None:
    """update：吃一张地图截图，返回截图上的地图类型（没有 seed 也不要 game.maps）。"""
    assert make_reader(data).update(load_image(f"地图类型-{map_type}")) == map_type


@pytest.mark.parametrize("map_type", ["2x2", "2x3", "3x2"])
def test_result_reads_type_and_second_row_types(data: GameData, map_type: str) -> None:
    """result：地图类型和第 2 层四个节点的属性（从左到右）和画面上一样。"""
    reader = make_reader(data)
    reader.update(load_image(f"地图类型-{map_type}"))
    result = reader.result()
    assert result.type == map_type
    assert result.types["2"] == SECOND_ROW[map_type]


@pytest.mark.parametrize("map_type", ["2x2", "2x3"])
def test_result_reads_first_row_types(data: GameData, map_type: str) -> None:
    """result：第 1 层两个节点的属性（从左到右）和画面上一样（3x2 那张的第 1 层被截断，不测）。"""
    reader = make_reader(data)
    reader.update(load_image(f"地图类型-{map_type}"))
    assert reader.result().types["1"] == FIRST_ROW[map_type]


def test_result_has_four_third_row_nodes_even_when_not_on_screen(data: GameData) -> None:
    """result：这张截图上没有第 3 层，第 3 层是 4 个节点、属性都没读到（None），第 1 层 2 个、第 2 层 4 个。"""
    reader = make_reader(data)
    reader.update(load_image("地图类型-2x2"))
    types = reader.result().types
    assert types["3"] == [None] * 4
    assert [len(types[row]) for row in ("1", "2", "3")] == [2, 4, 4]


def test_update_returns_none_for_screenshot_that_is_not_a_map(data: GameData) -> None:
    """update：不是地图的截图（研究员问换不换）返回 None。"""
    assert make_reader(data).update(load_image("研究员问换不换")) is None


def test_result_raises_runtime_error_when_no_map_was_seen(data: GameData) -> None:
    """result：一张地图都没吃到（或者只吃了不是地图的截图）：抛 RuntimeError。"""
    reader = make_reader(data)
    with pytest.raises(RuntimeError):
        reader.result()
    reader.update(load_image("研究员问换不换"))
    with pytest.raises(RuntimeError):
        reader.result()


def test_reader_keeps_map_type_after_following_non_map_frame(data: GameData) -> None:
    """update：先吃地图截图再吃不是地图的，result 还是先读到的那张的结果。"""
    reader = make_reader(data)
    reader.update(load_image("地图类型-2x3"))
    reader.update(load_image("研究员问换不换"))
    assert reader.result().type == "2x3"
    assert reader.result().types["2"] == SECOND_ROW["2x3"]


# ---------------------------------------------------------------- 连续帧样本

SAMPLES = Path(__file__).parent / "samples" / "route_map"
SAMPLE_DIRS = sorted(path for path in SAMPLES.iterdir() if path.is_dir())
STARTER_SCREEN = SAMPLES / "starter_screen.jpg"
# 样本里 3x2 只有一个、2x2 只有一个
EXPECTED_TYPES = {"2x3", "3x2", "2x2"}


def frames_of(sample: Path) -> Iterator[ImageChecker]:
    for path in sorted(sample.glob("*.jpg")):
        yield ImageChecker(path.read_bytes())


def answer_of(sample: Path) -> dict[str, Any]:
    return json.loads((sample / "answer.json").read_text(encoding="utf-8"))


def read_sample(
    data: GameData, sample: Path, before: list[ImageChecker] | None = None
) -> ScreenMap:
    """先吃 before 里的帧（不给就没有），再按顺序吃样本的所有帧，返回 result()。"""
    reader = make_reader(data)
    for image in [*(before or []), *frames_of(sample)]:
        reader.update(image)
    return reader.result()


@pytest.fixture(scope="module")
def sample_results(data: GameData) -> dict[str, ScreenMap]:
    """每个样本目录读出来的路线图，整个文件共用（每个样本要吃三十多帧，不用每条用例都重读）。"""
    return {sample.name: read_sample(data, sample) for sample in SAMPLE_DIRS}


def test_samples_cover_all_three_map_types() -> None:
    """样本里三种地图类型（2x3、3x2、2x2）都有。"""
    assert {answer_of(sample)["type"] for sample in SAMPLE_DIRS} == EXPECTED_TYPES


@pytest.mark.parametrize("sample", SAMPLE_DIRS, ids=lambda sample: sample.name)
def test_sample_frames_give_map_type_of_answer(
    sample_results: dict[str, ScreenMap], sample: Path
) -> None:
    """连续帧：读出的地图类型和 answer.json 的一样。"""
    assert sample_results[sample.name].type == answer_of(sample)["type"]


@pytest.mark.parametrize("row", ["1", "2", "3"])
@pytest.mark.parametrize("sample", SAMPLE_DIRS, ids=lambda sample: sample.name)
def test_sample_frames_give_every_node_type_of_answer(
    sample_results: dict[str, ScreenMap], sample: Path, row: str
) -> None:
    """连续帧：这一层每个节点读到的属性都在 answer.json 里这个节点的属性列表里，节点个数一样（第 1 层 2 个，第 2、3 层 4 个）。"""
    expected = answer_of(sample)["rows"][row]
    got = sample_results[sample.name].types[row]
    assert len(got) == len(expected)
    assert [type_id in types for type_id, types in zip(got, expected)] == [True] * len(expected)


@pytest.mark.parametrize("sample", SAMPLE_DIRS, ids=lambda sample: sample.name)
def test_sample_frames_give_boss_type_of_answer(
    sample_results: dict[str, ScreenMap], sample: Path
) -> None:
    """连续帧：读到的首领属性在 answer.json 的 boss 列表里（首领是双属性，地图上只标其中一个）。"""
    boss = sample_results[sample.name].boss
    assert boss is not None
    assert boss in answer_of(sample)["boss"]


@pytest.mark.parametrize("sample", SAMPLE_DIRS, ids=lambda sample: sample.name)
def test_starter_screen_frames_before_the_scan_do_not_spoil_first_row(
    data: GameData, sample: Path
) -> None:
    """开头先吃很多帧选宝可梦界面（真机上开场镜头之前有一百多帧，卡片上的属性标签不是路线图的标签）：
    第 1 层还是和 answer.json 一样，地图类型也一样。防止把卡片上的属性标签当成第 1 层投票。
    """
    starter = ImageChecker(STARTER_SCREEN.read_bytes())
    result = read_sample(data, sample, [starter] * 20)
    expected = answer_of(sample)
    assert result.type == expected["type"]
    assert [t in types for t, types in zip(result.types["1"], expected["rows"]["1"])] == [True] * 2


def test_starter_screen_alone_is_not_a_map(data: GameData) -> None:
    """只有选宝可梦界面的帧：update 返回 None；result 抛 RuntimeError（没读到路线图）。"""
    reader = make_reader(data)
    starter = ImageChecker(STARTER_SCREEN.read_bytes())
    for _ in range(5):
        assert reader.update(starter) is None
    with pytest.raises(RuntimeError):
        reader.result()


@pytest.mark.parametrize("sample", SAMPLE_DIRS, ids=lambda sample: sample.name)
def test_sample_frames_at_half_frame_rate_still_give_first_row_of_answer(
    data: GameData, sample: Path
) -> None:
    """帧率减半（样本里的帧再隔一帧取）：第 1 层每个节点的属性还是在 answer.json 里，地图类型也不变。
    读法不能只靠某个帧率下的计票碰巧对。
    """
    reader = make_reader(data)
    for path in sorted(sample.glob("*.jpg"))[::2]:
        reader.update(ImageChecker(path.read_bytes()))
    result = reader.result()
    expected = answer_of(sample)
    assert result.type == expected["type"]
    assert [t in types for t, types in zip(result.types["1"], expected["rows"]["1"])] == [True] * 2


def full_match(result: ScreenMap, expected: dict[str, Any]) -> list[bool]:
    """类型、三层每个节点、首领是不是都和 answer.json 一样（节点和首领读到的在答案列表里就算对）。"""
    checks = [result.type == expected["type"]]
    for row in ("1", "2", "3"):
        checks += [t in types for t, types in zip(result.types[row], expected["rows"][row])]
    checks.append(result.boss in expected["boss"])
    return checks


@pytest.mark.parametrize("stride", [1, 2])
@pytest.mark.parametrize("sample", SAMPLE_DIRS, ids=lambda sample: sample.name)
def test_sample_frames_at_lower_frame_rates_still_match_answer_in_full(
    data: GameData, sample: Path, stride: int
) -> None:
    """样本帧（已经是原始帧率的一半）再隔 stride - 1 帧取（stride 是 1、2；真机上没破解时实际处理的帧数约是原始的 1/2 到 1/3，相当于样本的 stride 1～2，隔 3 帧只剩原始的 1/6，不要求）：地图类型、三层每个节点、首领
    读到的都在 answer.json 里。读法不能只靠某个帧率下的计票碰巧对。
    """
    reader = make_reader(data)
    for path in sorted(sample.glob("*.jpg"))[::stride]:
        reader.update(ImageChecker(path.read_bytes()))
    checks = full_match(reader.result(), answer_of(sample))
    assert all(checks), checks


# 7 份真机样本量到的整排纵向间距（一排最高最低的标签占画面高度的比例，取各样本范围的中间）：{(地图类型, 层): 间距}
SPREADS = {
    ("2x2", 2): 0.1255,
    ("2x2", 3): 0.045,
    ("2x3", 2): 0.1665,
    ("2x3", 3): 0.1305,
    ("3x2", 2): 0.059,
    ("3x2", 3): 0.0575,
}

# 标准间距：每种地图类型第 2、3 层一排四个标签相邻的横向间距，占画面宽度的比例（GameConfig.path_row_gaps）
STANDARD_GAPS = [
    (map_type, layer, gaps)
    for map_type, layers in GameConfig.path_row_gaps.items()
    for layer, gaps in layers.items()
]


@pytest.mark.parametrize(
    ("map_type", "layer", "gaps"),
    STANDARD_GAPS,
    ids=lambda v: str(v) if not isinstance(v, tuple) else "",
)
def test_classify_standard_gaps_give_their_own_map_type_and_layer(
    data: GameData, map_type: str, layer: int, gaps: tuple[float, float, float]
) -> None:
    """按间距认层：六组标准横向间距配上各自真实的纵向间距，各自认成自己的（地图类型，第几层）。
    2x3 第 3 层的纵向间距（0.1305）按纵向间距会被当成 2x2，也要认成 2x3 的第 3 层。
    """
    reader: Any = make_reader(data)
    assert reader._classify(list(gaps), SPREADS[(map_type, layer)]) == (map_type, layer)


@pytest.mark.parametrize(("map_type", "layer"), [("2x3", 3), ("3x2", 2)])
def test_classify_still_separates_layers_with_three_pixels_of_noise(
    data: GameData, map_type: str, layer: int
) -> None:
    """2x3 的第 3 层、3x2 的第 2 层（这两排横向间距最接近）各个间距加减 3 个像素（占 1280 宽的 3/1280）的噪声，
    仍然认成自己的。
    """
    noise = 3 / 1280
    gaps = GameConfig.path_row_gaps[map_type][layer]
    noisy = [gap + noise * sign for gap, sign in zip(gaps, (1, -1, 1))]
    reader: Any = make_reader(data)
    assert reader._classify(noisy, SPREADS[(map_type, layer)]) == (map_type, layer)


def test_classify_returns_none_when_gaps_are_far_from_every_standard(data: GameData) -> None:
    """间距和哪一组标准间距都差得多（每个间距多出 0.05，超过容差 0.02）：不算一排路线图的标签，返回 None。"""
    gaps = [gap + 0.05 for gap in GameConfig.path_row_gaps["2x2"][2]]
    reader: Any = make_reader(data)
    assert reader._classify(gaps, SPREADS[("2x2", 2)]) is None


def test_classify_does_not_mix_2x3_third_row_with_3x2_second_row(data: GameData) -> None:
    """2x3 第 3 层和 3x2 第 2 层的横向间距最接近（第 2、3 个间距只差 0.5、0.7 个百分点）。
    各自的标准间距往对方那边挪 2 个像素（2/1280，第 1 个间距不变），配上各自真实的纵向间距（0.1305、0.059）：
    还是认成自己的，不会混。
    """
    reader: Any = make_reader(data)
    shift = 2 / 1280
    third = list(GameConfig.path_row_gaps["2x3"][3])
    second = list(GameConfig.path_row_gaps["3x2"][2])
    toward_second = [third[0], third[1] - shift, third[2] - shift]
    toward_third = [second[0], second[1] + shift, second[2] + shift]
    assert reader._classify(toward_second, SPREADS[("2x3", 3)]) == ("2x3", 3)
    assert reader._classify(toward_third, SPREADS[("3x2", 2)]) == ("3x2", 2)


def test_classify_second_row_type_comes_from_vertical_spread(data: GameData) -> None:
    """第 2 层的地图类型靠纵向间距定（约定：地图类型照旧按纵向间距判断）：2x2 第 2 层的标准横向间距，
    纵向间距是 2x2 的（0.1255）认成 ("2x2", 2)；纵向间距是 3x2 的（0.059）时 2x2 的第 2 层不在候选里，不会认成 ("2x2", 2)。
    （第 2 层各类型的横向间距挨得太近，取不出一组两边都不混的中间值，所以只证明不会认成纵向间距不符的类型。）
    """
    reader: Any = make_reader(data)
    gaps = list(GameConfig.path_row_gaps["2x2"][2])
    assert reader._classify(gaps, SPREADS[("2x2", 2)]) == ("2x2", 2)
    assert reader._classify(gaps, SPREADS[("3x2", 2)]) != ("2x2", 2)
