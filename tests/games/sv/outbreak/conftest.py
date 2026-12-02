"""sv/outbreak 测试共用：能读写的假内存（里面放着一张存档块表）、假的 PKHeX 服务、建好的 OutbreakSession。

- 假内存 BlockMemory：一块块分配的字节，peek_absolute、poke_absolute 真的读写；每读一次让假时钟走 0.05 秒
  （真机上读一次内存要时间；不走的话「一直读内存等它变」的循环在假时钟下永远出不来）。
- 存档块表 BlockStore：照 SaveBlocks 找块的办法摆好（48 字节一项，按 key 排序，项的开头是 key，偏移 8 是数据的地址）。
  PKHeX 的加解密在假的 PKHeX 服务里是原样返回，所以内存里放的就是明文。
- 假 PKHeX 服务 FakePkhex：在 Pkhex.execute 上替换，按脚本里的特征字串认是哪个脚本，认不出就抛 AssertionError。
- 动作、步骤里调用的别的操作（存档、重启游戏……）用 ob.stub(名字) 换成假的：按函数名在所有已加载的
  control_switch 模块里找到原函数，把每个模块里引用它的地方都换掉（所以拆文件、改 import 的别名都不影响）。

测试文件里不能写 from conftest import ...，所以对象的类型标成 Any。
"""

import importlib
import inspect
import logging
import struct
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from control_switch.clients import Pkhex
from control_switch.device import Devices
from control_switch.settings import build_settings

# 存档里一只宝可梦（队伍、盒子里）的长度、一个盒子几格；身边宝可梦的块：20 格、每格 0x1D4 字节
POKEMON_SIZE = 0x158
BOX_SLOTS = 30
OVERWORLD_SLOTS = 20
OVERWORLD_SLOT_SIZE = 0x1D4
OVERWORLD_BLOCK_SIZE = 5 + OVERWORLD_SLOTS * OVERWORLD_SLOT_SIZE

# 存档块的 key（来自 PKHeX.Core 的 SaveBlockAccessor9SV）
OVERWORLD = 0x173304D8
PLAYER_POSITION = 0x708D1511
PLAYER_FIELD = 0xF17EB014
ACTIVE = {"帕底亚": 0x6C375C8A, "北上乡": 0xBD7C2A04, "蓝莓学园": 0x19A98811}
# 北上乡第 0 个大量出现
SPECIES = 0x37E55F64
FORM = 0x69A930AB
FOUND = 0x7B688081
KNOCKOUTS = 0xB29D7978
TOTAL = 0x9E16873C
CENTER = 0x411A0C07

# 假的种类编号（游戏内部编号，一个字节放得下）
SPECIES_IDS = {"斯魔茶": 91, "百变怪": 92, "熔岩虫": 93, "鸭嘴火兽": 94, "麒麟奇": 95}
# 球的编号（0 是没有）
BALLS = ("", "大师球", "超级球", "高级球", "精灵球", "究极球")


def pk_bytes(ec: int, species: str, ball: str) -> bytes:
    """假的一只宝可梦数据：开头 4 字节加密常数，第 5 字节种类，第 6 字节球；种类是空字符串就是空格子。"""
    data = bytearray(POKEMON_SIZE)
    if species:
        data[:4] = ec.to_bytes(4, "little")
        data[4] = SPECIES_IDS[species]
        data[5] = BALLS.index(ball)
    return bytes(data)


def pokemon(
    name: str = "斯魔茶",
    shiny: bool = False,
    ec: int = 1234,
    marks: str = "",
    scale: int = 128,
    position: tuple[float, float, float] = (1554.0, 107.0, -657.0),
) -> dict[str, Any]:
    """PKHeX 脚本读身边的宝可梦时返回的一只（和 C# 脚本里 new { ... } 的字段一一对应）。"""
    return {
        "species": SPECIES_IDS[name],
        "name": name,
        "form": 1,
        "shiny": shiny,
        "nature": "固执",
        "ec": ec,
        "marks": marks,
        "scale": scale,
        "position": list(position),
        "ivs": [31, 31, 31, 31, 31, 31],
    }


class BlockMemory:
    """假 Memory：分配的每一块是一段字节，能读能写。"""

    def __init__(self, log: Callable[[tuple[Any, ...]], None], tick: Callable[[], None]) -> None:
        self.regions: list[tuple[int, bytearray]] = []
        self.pointers: dict[tuple[int, ...], int] = {}
        self.log = log
        self.tick = tick
        # 每次 peek 之后调用，让游戏模型跟着时间变化
        self.on_read: Callable[[], None] | None = None
        self.read_addresses: list[int] = []
        self.writes: list[tuple[int, bytes]] = []
        # 往这些范围写会被忽略（模拟写不进去）：(地址, 长度)
        self.frozen: list[tuple[int, int]] = []
        self.next_address = 0x10000000
        self.close_calls = 0

    def alloc(self, data: bytes) -> int:
        """放一块数据，返回它的地址。"""
        address = self.next_address
        self.next_address += (len(data) + 0xFFF) // 0x1000 * 0x1000 + 0x1000
        self.regions.append((address, bytearray(data)))
        return address

    def _find(self, address: int, size: int) -> tuple[bytearray, int]:
        for base, data in self.regions:
            if base <= address and address + size <= base + len(data):
                return data, address - base
        raise AssertionError(f"假内存里没有 {address:#x} 开始的 {size} 字节")

    def raw(self, address: int, size: int) -> bytes:
        """直接看内存里的字节，不算一次读。"""
        data, offset = self._find(address, size)
        return bytes(data[offset : offset + size])

    def put(self, address: int, content: bytes) -> None:
        """直接改内存里的字节，不算一次写，不受 frozen 影响。"""
        data, offset = self._find(address, len(content))
        data[offset : offset + len(content)] = content

    def freeze(self, address: int, size: int = 1) -> None:
        """之后往这个范围写的都被忽略。"""
        self.frozen.append((address, size))

    def title_id(self) -> str:
        return "0100A3D008C5C000"

    def peek(self, offset: int, size: int) -> bytes:
        raise AssertionError("outbreak 只用绝对地址读")

    def pointer_all(self, jumps: list[int]) -> int:
        key = tuple(jumps)
        if key not in self.pointers:
            raise AssertionError(f"假内存没有这条指针链 {[hex(jump) for jump in jumps]}")
        return self.pointers[key]

    def peek_absolute(self, address: int, size: int) -> bytes:
        self.tick()
        self.read_addresses.append(address)
        assert len(self.read_addresses) < 100000, "读内存太多次，实现停不下来"
        if self.on_read is not None:
            self.on_read()
        return self.raw(address, size)

    def poke_absolute(self, address: int, data: bytes) -> None:
        self.log(("poke", address, len(data)))
        self.writes.append((address, data))
        if any(
            address < start + size and start < address + len(data) for start, size in self.frozen
        ):
            return
        self.put(address, data)

    def close(self) -> None:
        self.close_calls += 1


class BlockStore:
    """内存里的存档块表：build 之后 SaveBlocks 能按 key 二分找到每一块。"""

    def __init__(self, memory: BlockMemory, pointer: tuple[int, ...]) -> None:
        self.memory = memory
        self.pointer = pointer
        self.addresses: dict[int, int] = {}
        self.table = 0

    def build(self, blocks: dict[int, bytes]) -> None:
        """把 blocks（key → 明文）摆进内存，指针链指向新的块表。再调一次就是游戏重启后摆在别的地址。"""
        self.addresses = {key: self.memory.alloc(data) for key, data in blocks.items()}
        entries = b"".join(
            struct.pack("<I4xQ", key, self.addresses[key]) + bytes(32) for key in sorted(blocks)
        )
        entries_address = self.memory.alloc(entries)
        header = bytes(8) + struct.pack("<QQ", entries_address, entries_address + len(entries))
        self.table = self.memory.alloc(header)
        self.memory.pointers[self.pointer] = self.table

    def address(self, key: int) -> int:
        return self.addresses[key]

    def set_byte(self, key: int, value: int) -> None:
        self.memory.put(self.addresses[key] + 1, bytes([value]))

    def get_byte(self, key: int) -> int:
        return self.memory.raw(self.addresses[key] + 1, 1)[0]

    def set_int(self, key: int, value: int) -> None:
        self.memory.put(self.addresses[key] + 1, value.to_bytes(4, "little"))

    def get_int(self, key: int) -> int:
        return int.from_bytes(self.memory.raw(self.addresses[key] + 1, 4), "little")

    def set_floats(self, key: int, values: tuple[float, ...]) -> None:
        self.memory.put(self.addresses[key] + 6, struct.pack(f"<{len(values)}f", *values))

    def get_floats(self, key: int, count: int = 3) -> tuple[float, ...]:
        return struct.unpack(f"<{count}f", self.memory.raw(self.addresses[key] + 6, 4 * count))


def byte_block(value: int) -> bytes:
    return bytes([3, value])


def int_block(value: int) -> bytes:
    return bytes([4]) + value.to_bytes(4, "little")


def bool_block(value: bool) -> bytes:
    return bytes([2 if value else 1])


def floats_block(values: tuple[float, ...]) -> bytes:
    return (
        bytes([0x0C])
        + struct.pack("<IB", len(values), 0x0B)
        + struct.pack(f"<{len(values)}f", *values)
    )


def default_blocks() -> dict[int, bytes]:
    """一个北上乡有 1 个大量出现（鸭嘴火兽、形态 0、击败 10/100）、人在北上乡的存档。"""
    return {
        ACTIVE["帕底亚"]: byte_block(0),
        ACTIVE["北上乡"]: byte_block(1),
        ACTIVE["蓝莓学园"]: byte_block(0),
        SPECIES: int_block(SPECIES_IDS["鸭嘴火兽"]),
        FORM: byte_block(0),
        FOUND: bool_block(True),
        KNOCKOUTS: int_block(10),
        TOTAL: int_block(100),
        CENTER: floats_block((1000.0, 100.0, -600.0)),
        PLAYER_POSITION: floats_block((1.0, 2.0, 3.0)),
        PLAYER_FIELD: byte_block(1),
        OVERWORLD: bytes([0x08])
        + (OVERWORLD_SLOTS * OVERWORLD_SLOT_SIZE).to_bytes(4, "little")
        + bytes(OVERWORLD_SLOTS * OVERWORLD_SLOT_SIZE),
    }


class FakePkhex:
    """假的 PKHeX 服务：按脚本里的特征字串认脚本，照 C# 脚本的输入输出回答。"""

    def __init__(self) -> None:
        self.overworld: list[dict[str, Any]] = []
        # 身边宝可梦那个块的长度；和 SaveBlocks 要的不一样就是指针链对不上
        self.overworld_size = OVERWORLD_SLOTS * OVERWORLD_SLOT_SIZE
        self.scripts: list[str] = []

    def execute(self, code: str, data: dict[str, Any]) -> Any:
        self.scripts.append(code)
        if '"header"' in code:
            return {"size": self.overworld_size, "pokemon": self.overworld}
        if "GetInternal9" in code:
            name = data["name"]
            return SPECIES_IDS.get(name)
        if "GetNational9" in code:
            names = {value: key for key, value in SPECIES_IDS.items()}
            return names[data["id"]]
        if "EncryptionConstant" in code and "balllist" in code:
            return self._change_ball(data)
        if "Crypt(" in code:
            return data["data"]
        raise AssertionError(f"假 PKHeX 认不出这个脚本：{code.strip()[:80]!r}")

    def _change_ball(self, data: dict[str, Any]) -> dict[str, Any] | None:
        raw = bytes.fromhex(data["data"])
        size = data["size"]
        for index in range(len(raw) // size):
            slot = raw[index * size : (index + 1) * size]
            if slot[4] == 0 or int.from_bytes(slot[:4], "little") != data["ec"]:
                continue
            if data["ball"] not in BALLS[1:]:
                return {"index": index, "name": "", "ball": "", "data": ""}
            names = {value: key for key, value in SPECIES_IDS.items()}
            changed = bytearray(slot)
            changed[5] = BALLS.index(data["ball"])
            return {
                "index": index,
                "name": names[slot[4]],
                "ball": BALLS[slot[5]],
                "data": changed.hex().upper(),
            }
        return None


@dataclass
class Sent:
    """一条推送。"""

    text: str
    files: Any


@dataclass
class ObStage:
    """outbreak 测试的舞台：OutbreakSession、假内存、存档块表、假 PKHeX 服务、推送记录，和换函数的方法。

    stage.log 里除了按键，还有：("poke", 地址, 长度)、("sleep", 秒数, watch() 的值)（只记 1 秒以上的 sleep）、
    和 stub 换掉的函数的调用 (函数名, 参数...)。
    """

    stage: Any
    sw: Any
    memory: BlockMemory
    store: BlockStore
    pkhex: FakePkhex
    replace: Callable[[Callable[..., Any], Callable[..., Any]], None]
    sent: list[Sent] = field(default_factory=list)
    # 每次 sleep 时记下的东西（比如主菜单开没开）
    watch: Callable[[], Any] | None = None
    party_addresses: list[int] = field(default_factory=list)
    box_address: int = 0
    # 存档块的 key：OVERWORLD、PLAYER_POSITION、PLAYER_FIELD、ACTIVE（字典）、SPECIES、FORM、FOUND、KNOCKOUTS、TOTAL、CENTER
    keys: Any = None

    @property
    def log(self) -> list[tuple[Any, ...]]:
        return self.stage.log

    def clicks(self) -> list[str]:
        return self.stage.clicks()

    def calls(self, name: str) -> list[tuple[Any, ...]]:
        """log 里 stub 换掉的某个函数的调用。"""
        return [entry for entry in self.log if entry[0] == name]

    def stub(self, name: str, result: Any = None) -> None:
        """把名叫 name 的函数换成假的：调用时在 log 里记 (name, 参数...)（不含 sw），返回 result。
        result 是可调用对象时，用同样的参数调用它，返回它的结果。
        """
        original = find_function(name)

        def fake(sw: Any, *args: Any, **kwargs: Any) -> Any:
            self.log.append((name, *args))
            return result(*args, **kwargs) if callable(result) else result

        self.replace(original, fake)

    def party_pointer(self, slot: int) -> tuple[int, ...]:
        base = self.sw.config.party_pointer
        return (*base[:2], base[2] + 8 * slot, *base[3:])

    def box_pointer(self, box: int) -> tuple[int, ...]:
        base = self.sw.config.box_pointer
        return (*base[:-1], base[-1] + box * BOX_SLOTS * POKEMON_SIZE)

    def put_party(self, slot: int, ec: int, species: str, ball: str) -> None:
        self.memory.put(self.party_addresses[slot], pk_bytes(ec, species, ball))

    def put_box(self, box: int, slot: int, ec: int, species: str, ball: str) -> None:
        offset = (box * BOX_SLOTS + slot) * POKEMON_SIZE
        self.memory.put(self.box_address + offset, pk_bytes(ec, species, ball))

    def party_ball(self, slot: int) -> str:
        return BALLS[self.memory.raw(self.party_addresses[slot], POKEMON_SIZE)[5]]

    def box_ball(self, box: int, slot: int) -> str:
        offset = (box * BOX_SLOTS + slot) * POKEMON_SIZE
        return BALLS[self.memory.raw(self.box_address + offset, POKEMON_SIZE)[5]]


def find_function(name: str) -> Callable[..., Any]:
    """在已加载的 control_switch 模块里找定义这个名字的函数（只在定义它的模块里找）。"""
    found: dict[int, Callable[..., Any]] = {}
    for module_name, module in list(sys.modules.items()):
        if not module_name.startswith("control_switch") or module is None:
            continue
        value = vars(module).get(name)
        if inspect.isfunction(value) and value.__module__ == module_name:
            found[id(value)] = value
    assert len(found) == 1, f"按名字 {name} 找到 {len(found)} 个函数"
    return next(iter(found.values()))


@pytest.fixture
def ob(stage: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ObStage:
    """建好的 OutbreakSession：带假内存和假 PKHeX；日志、截图指到临时目录；推送只记录不发。"""
    importlib.import_module("control_switch.games.sv.outbreak")
    from control_switch.games.sv.outbreak.session import OutbreakSession

    clock = stage.clock
    fake_pkhex = FakePkhex()
    monkeypatch.setattr(Pkhex, "execute", lambda self, code, data: fake_pkhex.execute(code, data))
    memory = BlockMemory(stage.log.append, lambda: clock.sleep(0.05))
    old = stage.sw
    sw = OutbreakSession(build_settings({}), Devices(old.screen, old.controller, memory))
    sw.config.log_dir = tmp_path / "logs"
    sw.config.shiny_dir = tmp_path / "shinys"
    sw.config.wait.interval = 0.5
    stage.sw = sw

    store = BlockStore(memory, tuple(sw.config.block_key_pointer))
    store.build(default_blocks())

    def replace(original: Callable[..., Any], replacement: Callable[..., Any]) -> None:
        for module_name, module in list(sys.modules.items()):
            if not module_name.startswith("control_switch") or module is None:
                continue
            for attribute, value in list(vars(module).items()):
                if value is original:
                    monkeypatch.setattr(module, attribute, replacement)

    result = ObStage(stage, sw, memory, store, fake_pkhex, replace)
    result.keys = SimpleNamespace(
        OVERWORLD=OVERWORLD,
        PLAYER_POSITION=PLAYER_POSITION,
        PLAYER_FIELD=PLAYER_FIELD,
        ACTIVE=ACTIVE,
        SPECIES=SPECIES,
        FORM=FORM,
        FOUND=FOUND,
        KNOCKOUTS=KNOCKOUTS,
        TOTAL=TOTAL,
        CENTER=CENTER,
    )

    # 队伍每一格、盒子、人现在的坐标
    for slot in range(sw.config.party_size):
        address = memory.alloc(bytes(POKEMON_SIZE))
        result.party_addresses.append(address)
        memory.pointers[result.party_pointer(slot)] = address
    result.box_address = memory.alloc(bytes(sw.config.box_count * BOX_SLOTS * POKEMON_SIZE))
    for box in range(sw.config.box_count):
        memory.pointers[result.box_pointer(box)] = (
            result.box_address + box * BOX_SLOTS * POKEMON_SIZE
        )
    memory.pointers[tuple(sw.config.player_pointer)] = memory.alloc(struct.pack("<3f", 0, 0, 0))

    def record(text: str, files: Any = None) -> None:
        result.sent.append(Sent(text, files))

    monkeypatch.setattr(sw.notifier, "send", record)
    monkeypatch.setattr(sw.notifier, "send_everyone", record)

    sleep = time.sleep

    def recording_sleep(seconds: float) -> None:
        if seconds >= 1.0:
            result.log.append(("sleep", seconds, result.watch() if result.watch else None))
        sleep(seconds)

    monkeypatch.setattr(time, "sleep", recording_sleep)
    return result


class SaveMenu:
    """主菜单里存档的画面：phase 是 "menu"、"prompt"（确认框）、"saving"（按了「是」，存档中，菜单还在）、
    "dialog"（存好了的对话）、"overworld"、"picnic"。

    菜单按 R 出确认框；确认框按 A：0.5 秒后身边宝可梦那个块变成新的，2.5 秒后出「存好了」的对话
    （真机上量的）；对话按 B 回到菜单。swallow_a：前几次 A 被吞了（确认框还在，什么都没发生）。
    """

    def __init__(self, ob: ObStage, swallow_a: int = 0, phase: str = "menu") -> None:
        self.ob = ob
        self.phase = phase
        self.swallow_a = swallow_a
        # 块变了几次
        self.saves = 0
        self.block_at: float | None = None
        self.dialog_at: float | None = None
        ob.stage.on_click = self.press
        ob.stage.set_verify(
            is_main_menu=lambda: self.now() in ("menu", "saving"),
            is_prompt=lambda: self.now() == "prompt",
            is_dialog=lambda: self.now() == "dialog",
        )
        ob.memory.on_read = self.update
        ob.watch = self.menu_open

    def menu_open(self) -> bool:
        """主菜单一直开着：菜单本身、确认框、存档中、存好了的对话都算（野外和野餐不算）。"""
        return self.now() in ("menu", "prompt", "saving", "dialog")

    def update(self) -> None:
        now = self.ob.stage.clock.now
        if self.block_at is not None and now >= self.block_at:
            self.block_at = None
            self.saves += 1
            self.ob.memory.put(
                self.ob.store.address(self.ob.keys.OVERWORLD) + 5, self.saves.to_bytes(4, "little")
            )
        if self.phase == "saving" and self.dialog_at is not None and now >= self.dialog_at:
            self.phase = "dialog"

    def now(self) -> str:
        self.update()
        return self.phase

    def press(self, button: str) -> None:
        phase = self.now()
        now = self.ob.stage.clock.now
        if phase == "menu" and button == "R":
            self.phase = "prompt"
        elif phase == "prompt" and button == "A":
            if self.swallow_a:
                self.swallow_a -= 1
            else:
                self.phase = "saving"
                self.block_at = now + 0.5
                self.dialog_at = now + 2.5
        elif phase == "dialog" and button == "B":
            self.phase = "menu"


@pytest.fixture
def make_save_menu(ob: ObStage) -> Callable[..., SaveMenu]:
    """返回一个函数：建一个存档的画面模型（参数同 SaveMenu，不含 ob）。"""

    def factory(swallow_a: int = 0, phase: str = "menu") -> SaveMenu:
        return SaveMenu(ob, swallow_a, phase)

    return factory


@pytest.fixture
def make_pokemon() -> Callable[..., dict[str, Any]]:
    """返回 pokemon 函数：造一只 PKHeX 脚本读身边宝可梦时返回的宝可梦。"""
    return pokemon


def field_of(item: Any, name: str) -> Any:
    """取 read_overworld 读到的一只的字段：不管它是字典还是带属性的对象。"""
    return item[name] if isinstance(item, dict) else getattr(item, name)


@pytest.fixture
def get_field() -> Callable[[Any, str], Any]:
    """返回 field_of 函数。"""
    return field_of


class ListHandler(logging.Handler):
    """把日志记在列表里（stage 夹具会换掉根 logger 的 handler，pytest 的 caplog 用不了）。"""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


@pytest.fixture
def log_messages() -> list[str]:
    """返回一个列表，这个测试里写的日志（根 logger）都会记进去。"""
    handler = ListHandler()
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)
    return handler.messages
