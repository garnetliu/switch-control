"""极巨大冒险测试共用的 fixture：固定了手写名单和打分参数的配置、数据、基准 seed 的 Lair。

GameConfig 里的已抓名单（lair_caught）、第一次抽数的上限和各项打分参数以后会改，
测试里用子类把它们固定成现在的值，期望值就不会跟着配置变。
"""

import importlib
import logging
import shutil
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

from control_switch.clients import Log, PokemonRecord
from control_switch.config import BaseConfig
from control_switch.device import Devices
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.game_data import GameData
from control_switch.games.swsh.lair.lair import Lair
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.team_status import TeamStatus
from control_switch.types import Hsv, Rect
from control_switch.verify import ImageChecker
from control_switch.verify.text import contains

# 超梦基准图的 seed，见 game_config.py 里 boss_faint_half 的注释
SEED = 3076008315599927110


class FixedConfig(GameConfig):
    """已抓名单（还能遇到的神兽 21 只）、第一次抽数的上限、打分和极巨化轮换的参数都固定。"""

    lair_caught = (
        "tapu-fini",
        "xerneas",
        "tapu-koko",
        "solgaleo",
        "mewtwo",
        "tapu-bulu",
        "tornadus-incarnate",
        "tapu-lele",
    )
    # 剑的存档：遇不到盾限定的 8 只
    lair_other_version = GameConfig.lair_version_exclusives["0100ABF008968000"]
    lair_first_draw_top = 20
    dynamax_turns = 3
    dynamax_wait = 3
    dynamax_hp = 1.9
    stage_sure_damage = 1.0
    stage_likely_damage = 0.6
    stage_own_rate = 1.0
    stage_team_rate = 1.4
    stage_base_rate = 0.05
    stage_max_turns = 10
    stage_weak_turns = 1.58
    boss_kill_attack = 1.0
    boss_turn_rate = 0.68
    boss_turns = 3
    boss_max_turns = 10
    boss_faint_half = 0.8
    boss_faint_power = 4
    boss_hurt_scale = 3.0
    boss_hurt_exponent = 3
    stage_weights = (0.3, 0.2, 0.1)
    no_swap_probability = 1 / 8


@pytest.fixture(scope="session")
def fixed_config() -> FixedConfig:
    """固定了名单和参数的配置。"""
    return FixedConfig()


@pytest.fixture(scope="session")
def fixed_data(fixed_config: FixedConfig) -> GameData:
    """用固定了名单的配置读 src/control_switch/games/swsh/data/，只读。"""
    return GameData(fixed_config)


@pytest.fixture
def lair0(fixed_data: GameData) -> Lair:
    """基准 seed，extra 是 0。"""
    return Lair(fixed_data, SEED, 0)


class RecordingNotifier:
    """假 notifier：记下 send 和 send_everyone 的文字和附件，不发消息。"""

    def __init__(self) -> None:
        self.sent: list[tuple[str, list[Path]]] = []
        self.sent_everyone: list[tuple[str, list[Path]]] = []

    def send(self, text: str, files: Sequence[str | Path] | None = None) -> None:
        self.sent.append((text, [Path(path) for path in files or []]))

    def send_everyone(self, text: str, files: Sequence[str | Path] | None = None) -> None:
        self.sent_everyone.append((text, [Path(path) for path in files or []]))


class FakeImage:
    """假截图：用字典说明各个区域上读到的文字、颜色占比、菜单这些，代替真的 ImageChecker。

    没有写到的区域，读到的文字是空字符串，颜色占比是 0，selected 是 -1，找不到菜单；
    和别的假截图比（difference）时，同一张算没变，不同的两张算变了。
    颜色占比也可以给一个函数 ratio_fn(区域, 颜色下限)，每次问的时候现算（画面要随着按键变化时用）。
    """

    def __init__(
        self,
        *,
        texts: Mapping[Rect, str] | None = None,
        black: bool = False,
        ratios: Mapping[tuple[Rect, Hsv], float] | None = None,
        ratio_fn: Callable[[Rect, Hsv], float] | None = None,
        selected: int | Mapping[tuple[Rect, ...], int] = -1,
        menu: tuple[Rect, list[tuple[str, Rect]]] | None = None,
        lines: Mapping[Rect, list[tuple[str, Rect]]] | None = None,
        edge: float = 0.0,
    ) -> None:
        self._texts = dict(texts or {})
        self._black = black
        self._ratios = dict(ratios or {})
        self._ratio_fn = ratio_fn
        self._selected = selected
        self._menu = menu
        self._lines = dict(lines or {})
        self._edge = edge
        # 检查过的区域和检查的说明，capture 会记进 Frame；假截图不记
        self.marks: list[Any] = []
        self.saved: list[str] = []

    def read_text(self, rect: Rect, *, label: str = "") -> str:
        return self._texts.get(rect, "")

    def has_text(
        self, rect: Rect, text: str, min_similarity: float = 0.8, *, label: str = ""
    ) -> bool:
        return contains(self.read_text(rect), text, min_similarity)

    def is_black(self) -> bool:
        return self._black

    def color_ratio(self, rect: Rect, lower: Hsv, upper: Hsv, *, label: str = "") -> float:
        if self._ratio_fn is not None:
            return self._ratio_fn(rect, lower)
        return self._ratios.get((rect, lower), 0.0)

    def has_color(
        self, rect: Rect, lower: Hsv, upper: Hsv, min_ratio: float, *, label: str = ""
    ) -> bool:
        return self.color_ratio(rect, lower, upper) > min_ratio

    def selected(self, rects: Sequence[Rect]) -> int:
        if isinstance(self._selected, int):
            return self._selected
        return self._selected.get(tuple(rects), -1)

    def find_menu(self, area: Rect) -> tuple[Rect, list[tuple[str, Rect]]] | None:
        return self._menu

    def text_lines(self, rect: Rect, *, label: str = "") -> list[tuple[str, Rect]]:
        return self._lines.get(rect, [])

    def edge_ratio(self, rect: Rect, *, label: str = "") -> float:
        return self._edge

    def difference(self, other: Any, rect: Rect, *, label: str = "") -> float:
        """和另一张截图比某个区域：登记的是同一张假截图算没变（0），不同的假截图算变了（100）。"""
        return 0.0 if other is self else 100.0

    def save(self, path: str) -> None:
        self.saved.append(path)
        Path(path).write_bytes(b"fake image")


class FakeImages:
    """假截图的登记处：每张假截图换成一串独一无二的字节，放进假 Screen 里；
    actions.capture 里创建 ImageChecker 的地方换成按这串字节找回假截图，不认识的字节（真截图）照常用真的 ImageChecker。
    """

    def __init__(self) -> None:
        self._images: dict[bytes, FakeImage] = {}

    def add(self, **kwargs: Any) -> bytes:
        """登记一张假截图，返回它在假 Screen 里的字节。参数同 FakeImage。"""
        token = f"fake-image-{len(self._images)}".encode()
        self._images[token] = FakeImage(**kwargs)
        return token

    def checker(self, data: bytes) -> Any:
        """代替 ImageChecker(data)。"""
        image = self._images.get(data)
        return image if image is not None else ImageChecker(data)

    def image(self, token: bytes) -> FakeImage:
        """按字节取回登记过的假截图。"""
        return self._images[token]


def _patch_menu_functions(monkeypatch: pytest.MonkeyPatch) -> None:
    """games/swsh/verify/ 下的 find_menu、menu_selected 是看真截图的函数（不是 ImageChecker 的方法）。
    所有引用了它们的模块里，这两个名字换成：传进来的是假截图就问假截图（FakeImage.find_menu、FakeImage.selected），
    不是就照常用真的函数。
    """
    verify = importlib.import_module("control_switch.games.swsh.verify")

    def dispatch(original: Callable[..., Any], method: str) -> Callable[..., Any]:
        def wrapper(image: Any, *args: Any, **kwargs: Any) -> Any:
            if isinstance(image, FakeImage):
                return getattr(image, method)(*args)
            return original(image, *args, **kwargs)

        return wrapper

    for name, method in (("find_menu", "find_menu"), ("menu_selected", "selected")):
        original = getattr(verify, name)
        replacement = dispatch(original, method)
        for module_name, module in list(sys.modules.items()):
            if module is None or not module_name.startswith("control_switch"):
                continue
            if vars(module).get(name) is original:
                monkeypatch.setattr(module, name, replacement)


@pytest.fixture
def fake_images(monkeypatch: pytest.MonkeyPatch) -> FakeImages:
    """假截图的登记处，actions.capture 里的 ImageChecker 已经换成按它找回假截图；
    找菜单、认选中项的函数（games/swsh/verify/）遇到假截图时问假截图。
    """
    images = FakeImages()
    screen_module = importlib.import_module("control_switch.actions.capture")
    monkeypatch.setattr(screen_module, "ImageChecker", images.checker)
    _patch_menu_functions(monkeypatch)
    return images


@pytest.fixture
def lair_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, clean_root_logger: logging.Logger
) -> Iterator[Path]:
    """GameConfig 的数据目录、运行状态、闪光截图目录都指到临时目录，等画面的超时设成 1 秒，截图和补按的间隔设成 0。
    日志的目录由 lair_log 给（在 lair_root 下面）；根 logger 在测试开始前清空、结束后清掉测试里加上的 handler。

    data_dir 里只有 lair_event_LUT.json 是从仓库的 src/control_switch/games/swsh/data 复制的（path 步骤会写它，不能写仓库里的），
    其余文件都是软链接，指回仓库，只读。
    名单、打分参数固定成 FixedConfig 里的值，首领是 tapu-lele。
    要在创建 LairSession 之前用，所以要用 LairSession 的测试都要用到它。
    """
    root = tmp_path / "lair"
    data_dir = root / "data" / "swsh"
    data_dir.mkdir(parents=True)
    written_file = "lair_event_LUT.json"
    for source in GameConfig.data_dir.iterdir():
        if source.name == written_file:
            shutil.copy2(source, data_dir / source.name)
        else:
            (data_dir / source.name).symlink_to(source)
    for name, value in vars(FixedConfig).items():
        if not name.startswith("__"):
            monkeypatch.setattr(GameConfig, name, value)
    monkeypatch.setattr(GameConfig, "boss", "tapu-lele")
    monkeypatch.setattr(GameConfig, "data_dir", data_dir)
    monkeypatch.setattr(GameConfig, "game_state_dir", root / "runs" / "state")
    monkeypatch.setattr(GameConfig, "shiny_dir", root / "runs" / "shinys")
    # 不要比 1 秒短：第一次建 ImageChecker 要初始化 OCR。steps 的测试用假时钟，在 steps/conftest.py 里改回 60 秒
    monkeypatch.setattr(BaseConfig, "wait_timeout", 1.0)
    monkeypatch.setattr(BaseConfig, "capture_interval", 0.0)
    monkeypatch.setattr(BaseConfig, "press_interval", 0.0)
    yield root


def lair_log(lair_root: Path, switch: str = "test") -> Log:
    """这台机器跑 swsh/lair 的日志：目录在 lair_root/runs/logs/swsh/lair/机器名，已经 start
    （步骤里每一轮开始时调 sw.log.new_round()，要先 start）。
    """
    log = Log(lair_root / "runs" / "logs" / "swsh" / "lair" / switch)
    log.start()
    return log


@pytest.fixture
def make_log(lair_root: Path) -> Callable[..., Log]:
    """返回一个函数：make_log(机器名="test")，返回这台机器跑 swsh/lair 的、已经 start 的日志（目录见 lair_log）。
    测试里直接创建 LairSession 时用。
    """

    def factory(switch: str = "test") -> Log:
        return lair_log(lair_root, switch)

    return factory


@pytest.fixture
def make_lair_session(
    lair_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    make_screen: Callable[..., Any],
    controller: Any,
    make_memory: Callable[..., Any],
) -> Callable[..., LairSession]:
    """返回一个函数：用假设备建 LairSession，notifier 换成 RecordingNotifier。

    参数：images 是假 Screen 依次给的图片字节（不给就是一张空白）；title_id、data（地址对应的字节）、
    pointers 给假 Memory；switch 是机器名，不给是 test（状态文件 game.机器名.yaml 的名字用它）；
    keep_path 设到 GameConfig.keep_path，不给是 False。假 Controller 就是 controller 这个 fixture；假 Screen 和假 Memory
    可以通过 session.screen、session.memory 取到。
    """

    def factory(
        images: Sequence[bytes] = (b"blank",),
        *,
        title_id: str | None = None,
        data: Mapping[int, bytes] | None = None,
        pointers: Mapping[tuple[int, ...], int] | None = None,
        switch: str = "test",
        keep_path: bool = False,
    ) -> LairSession:
        monkeypatch.setattr(GameConfig, "keep_path", keep_path)
        memory = (
            make_memory(data=data, pointers=pointers)
            if title_id is None
            else make_memory(title_id, data, pointers)
        )
        devices = Devices(make_screen(images), controller, memory)
        session = LairSession(switch, devices, lair_log(lair_root, switch))
        monkeypatch.setattr(session, "notifier", RecordingNotifier())
        return session

    return factory


class FakePk8Reader:
    """假的 Pk8Reader：按地址返回事先给定的 PokemonRecord，记下读过的地址。"""

    def __init__(self, records: Mapping[int, PokemonRecord]) -> None:
        self.records = dict(records)
        self.reads: list[list[int]] = []

    def read(self, addresses: Sequence[int]) -> list[PokemonRecord]:
        self.reads.append(list(addresses))
        return [self.records[address] for address in addresses]


@pytest.fixture
def make_pk8() -> Callable[[Mapping[int, PokemonRecord]], FakePk8Reader]:
    """返回一个函数：传入 {地址: 记录}，返回假的 Pk8Reader。"""
    return FakePk8Reader


# ---------------------------------------------------------------- 选宝可梦界面的截图

SELECTION_SCREEN = Path(__file__).resolve().parents[3] / "images" / "选宝可梦的界面-有对话框.jpg"

# 比例的矩形：(左, 上, 右, 下)
RatioRect = tuple[float, float, float, float]

# 左下角「你可以租用宝可梦，并带上它去探险！」对话框，比实际的大一圈
DIALOG_AREA: RatioRect = (0.24, 0.78, 0.76, 0.97)


PaintWhite = Callable[[bytes, Sequence[RatioRect]], bytes]


@pytest.fixture
def paint_white() -> PaintWhite:
    """返回一个函数：把图片（任意格式的字节）上每个比例矩形涂成白色，返回 PNG 字节。"""

    def paint(data: bytes, areas: Sequence[RatioRect]) -> bytes:
        decoded = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        assert decoded is not None
        image = np.asarray(decoded).copy()
        height, width = image.shape[:2]
        for left, top, right, bottom in areas:
            image[
                round(top * height) : round(bottom * height),
                round(left * width) : round(right * width),
            ] = 255
        ok, encoded = cv2.imencode(".png", image)
        assert ok
        return encoded.tobytes()

    return paint


@pytest.fixture
def selection_screen_without_dialog(paint_white: PaintWhite) -> bytes:
    """选宝可梦界面的截图，左下角的对话框涂成了白色（相当于对话框已经消失；第三张卡片的下半被一起涂掉了）。"""
    return paint_white(SELECTION_SCREEN.read_bytes(), [DIALOG_AREA])


@pytest.fixture
def make_screen_session(
    lair_root: Path, make_screen: Callable[..., object], controller: object
) -> Callable[[bytes], LairSession]:
    """返回一个函数：传入截图字节，返回没破解的机器（has_memory 是 False）上的 LairSession，屏幕一直是这张图。"""

    def factory(picture: bytes) -> LairSession:
        devices = Devices(make_screen([picture]), controller, None)  # type: ignore[arg-type]
        sw = LairSession("test", devices, lair_log(lair_root))
        assert sw.has_memory is False
        return sw

    return factory


class KeyScreen:
    """假 Screen：平时显示 battle 那张截图，最后按的键在 by_key 里时显示这个键对应的截图。

    比如 {"Y": 宝可梦列表}：按 Y 之后是列表，再按 B 回到 battle。FakeController 记着按过的键，这里直接看它。
    """

    def __init__(self, battle: bytes, by_key: Mapping[str, bytes], pressed: list[str]) -> None:
        self._battle = battle
        self._by_key = dict(by_key)
        self._pressed = pressed

    def pixel_peek(self) -> bytes:
        if self._pressed:
            return self._by_key.get(self._pressed[-1], self._battle)
        return self._battle

    def close(self) -> None:
        pass


@pytest.fixture
def make_key_session(
    lair_root: Path, controller: Any, make_memory: Callable[..., Any]
) -> Callable[..., LairSession]:
    """返回一个函数：make(battle, by_key, memory=False)，屏幕是 KeyScreen(battle, by_key)，返回 LairSession。

    memory 是 False 时是没破解的机器（Devices 里 memory 是 None，has_memory 是 False），否则带假 Memory。
    建好的 session 不是第 4 场、没有路线图。
    """

    def factory(
        battle: bytes, by_key: Mapping[str, bytes] | None = None, memory: bool = False
    ) -> LairSession:
        screen = KeyScreen(battle, by_key or {}, controller.pressed)
        devices = Devices(screen, controller, make_memory() if memory else None)  # type: ignore[arg-type]
        sw = LairSession("test", devices, lair_log(lair_root))
        assert sw.has_memory is memory
        sw.game.num_caught = 0
        sw.game.maps = None
        return sw

    return factory


# ---------------------------------------------------------------- 假的 SampleCollector


class FakeSamples:
    """假的采样本接口：记下每次调用，什么都不做。calls 里每项是 (方法名, sw, 其余参数)。"""

    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []

    def note_ore(self, sw: LairSession, image: ImageChecker) -> None:
        self.calls.append(("note_ore", sw, image))

    def rentals(self, sw: LairSession, name_ids: list[str]) -> None:
        self.calls.append(("rentals", sw, name_ids))

    def battle_team(self, sw: LairSession, status: TeamStatus) -> None:
        self.calls.append(("battle_team", sw, status))

    def battle_opponent(self, sw: LairSession, name_id: str) -> None:
        self.calls.append(("battle_opponent", sw, name_id))

    def ore(self, sw: LairSession, count: int) -> None:
        self.calls.append(("ore", sw, count))

    def route_frame(self, sw: LairSession, image: ImageChecker) -> None:
        self.calls.append(("route_frame", sw, image))

    def route_scan_done(self, sw: LairSession) -> None:
        self.calls.append(("route_scan_done", sw))


@pytest.fixture
def attach_fake_samples() -> Callable[[LairSession], FakeSamples]:
    """返回一个函数：把 session 里的采样本接口（sw.samples）换成 FakeSamples，返回它。"""

    def attach(sw: LairSession) -> FakeSamples:
        fake = FakeSamples()
        sw.samples = fake
        return fake

    return attach
