"""核对 PKHeX 服务（docker/pkhex-reader）的固定接口。

    uv run python scripts/check_pkhex_api.py [服务地址]            读 samples.json，逐条请求、和标准答案比
    uv run python scripts/check_pkhex_api.py [服务地址] --record   用 execute 跑旧脚本，重新生成 samples.json

服务地址默认 http://127.0.0.1:8787。只用标准库。
标准答案不用固定接口自己的输出：pokemon/parse 的是从真机读的宝可梦，画面上看得到的字段按截图填
（samples/pk8-captures.json、samples/pk9-captures.json），画面上看不到的用 execute 跑旧脚本原文；
其余接口用 execute 跑旧脚本原文。
没有独立标准答案的字段，样本里的 unchecked 写明不比。以后加了新接口，在 SAMPLE_BUILDERS 里加一个函数就行。
"""

import json
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

DEFAULT_URL = "http://127.0.0.1:8787"
SAMPLES_PATH = Path(__file__).resolve().parent.parent / "docker" / "pkhex-reader" / "samples.json"
PARTY_SIZE = 0x158

Json = Any


# ---------------------------------------------------------------- 请求


# 服务在本机，不走 shell 里设的代理（代理连不上本机服务时回的是它自己的错误页）
NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class NotJsonError(Exception):
    """服务回了错误状态码，响应体又不是 JSON（比如旧镜像上没有这个接口回 404、响应体是空的，或者代理回的错误页）。"""

    def __init__(self, status: int, body: str):
        super().__init__(f"HTTP {status}，响应体不是 JSON：{body[:200]!r}")


def post(url: str, path: str, body: Json) -> Json:
    """POST JSON，返回解析后的响应；400 之类的错误响应体是 JSON 的也返回。"""
    request = urllib.request.Request(
        url + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with NO_PROXY_OPENER.open(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raw = error.read().decode(errors="replace")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise NotJsonError(error.code, raw) from error


def execute(url: str, code: str, data: Json) -> Json:
    """用 execute 跑一段 C# 脚本，data 在脚本里是 Input。"""
    response = post(url, "/api/v1/execute", {"code": code, "input": data})
    if "result" not in response:
        raise RuntimeError(f"execute 失败：{response}")
    return response["result"]


# ---------------------------------------------------------------- 核对


def diff(
    expected: Json, actual: Json, unchecked: frozenset[str] = frozenset(), path: str = ""
) -> list[str]:
    """两个 JSON 的差别，每条写明是哪个字段。

    unchecked 里的字段不比，因为这个字段没有独立的标准答案；列表的下标写成 []，例如 pokemon[].ball。
    """
    if re.sub(r"\[\d+\]", "[]", path) in unchecked:
        return []
    if isinstance(expected, dict) and isinstance(actual, dict):
        lines = []
        for key in sorted(expected.keys() | actual.keys()):
            where = f"{path}.{key}" if path else key
            if re.sub(r"\[\d+\]", "[]", where) in unchecked:
                continue
            if key not in actual:
                lines.append(f"{where}：缺少，期望 {expected[key]!r}")
            elif key not in expected:
                lines.append(f"{where}：多出来了，值是 {actual[key]!r}")
            else:
                lines.extend(diff(expected[key], actual[key], unchecked, where))
        return lines
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return [f"{path}：长度期望 {len(expected)}，实际 {len(actual)}"]
        return [
            line
            for i, (e, a) in enumerate(zip(expected, actual))
            for line in diff(e, a, unchecked, f"{path}[{i}]")
        ]
    if expected != actual or type(expected) is not type(actual):
        return [f"{path}：期望 {expected!r}，实际 {actual!r}"]
    return []


def check(url: str) -> int:
    samples = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))
    failed = 0
    for sample in samples:
        try:
            actual = post(url, sample["path"], sample["request"])
        except NotJsonError as error:
            failed += 1
            print(f"不一样：{sample['name']}（{sample['path']}）")
            print(f"  {error}")
            continue
        except OSError as error:
            print(f"连不上 {url}：{error}")
            return 2
        lines = diff(sample["expected"], actual, frozenset(sample.get("unchecked", [])))
        if lines:
            failed += 1
            print(f"不一样：{sample['name']}（{sample['path']}）")
            for line in lines:
                print(f"  {line}")
    if failed:
        print(f"{len(samples)} 条里有 {failed} 条不一样")
        return 1
    print(f"{len(samples)} 条全部一样")
    return 0


# ---------------------------------------------------------------- 生成样本：旧脚本
# 下面是接口搬到服务端之前，写在 src/ 里的 C# 脚本的副本：生成样本不能依赖 src/，那边的脚本以后会删掉。

CRYPT_SCRIPT = """
byte[] Crypt(uint key, byte[] data)
{
    var rng = new SCXorShift32(key);
    for (var i = 0; i < data.Length; i++)
        data[i] = (byte)(data[i] ^ rng.Next());
    return data;
}
return Convert.ToHexString(Crypt(
    Input.GetProperty("key").GetUInt32(),
    Convert.FromHexString(Input.GetProperty("data").GetString()!)));
"""

OVERWORLD_SCRIPT = """
byte[] Crypt(uint key, byte[] data)
{
    var rng = new SCXorShift32(key);
    for (var i = 0; i < data.Length; i++)
        data[i] = (byte)(data[i] ^ rng.Next());
    return data;
}
var block = Crypt(
    Input.GetProperty("key").GetUInt32(),
    Convert.FromHexString(Input.GetProperty("data").GetString()!));
var header = Input.GetProperty("header").GetInt32();
var slot = Input.GetProperty("slot").GetInt32();
var pkSize = Input.GetProperty("pk_size").GetInt32();
var strings = GameInfo.GetStrings("zh-Hans");
var pokemon = Enumerable.Range(0, (block.Length - header) / slot)
    .Select(i => new { pk = new PK9(block[(header + i * slot)..(header + i * slot + pkSize)]), at = header + i * slot + pkSize })
    .Where(e => e.pk.Species != 0)
    .Select(e => new { e.pk, x = BitConverter.ToSingle(block, e.at), y = BitConverter.ToSingle(block, e.at + 4), z = BitConverter.ToSingle(block, e.at + 8) })
    .Select(e => new
    {
        species = e.pk.Species,
        name = strings.specieslist[e.pk.Species],
        form = e.pk.Form,
        shiny = e.pk.IsShiny,
        nature = strings.natures[(int)e.pk.Nature],
        ec = e.pk.EncryptionConstant,
        marks = string.Join("、", e.pk.GetType().GetProperties()
            .Where(p => p.PropertyType == typeof(bool) && p.Name.StartsWith("RibbonMark") && (bool)p.GetValue(e.pk)!)
            .Select(p => strings.Ribbons.GetName(p.Name))),
        scale = e.pk.Scale,
        position = new[] { e.x, e.y, e.z },
        ivs = new[] { e.pk.IV_HP, e.pk.IV_ATK, e.pk.IV_DEF, e.pk.IV_SPA, e.pk.IV_SPD, e.pk.IV_SPE },
    })
    .ToArray();
return new { size = BitConverter.ToInt32(block, 1), pokemon };
"""

SPECIES_ID_SCRIPT = """
var id = Array.IndexOf(GameInfo.GetStrings("zh-Hans").specieslist, Input.GetProperty("name").GetString());
return id <= 0 ? null : (int?)SpeciesConverter.GetInternal9((ushort)id);
"""
SPECIES_NAME_SCRIPT = """
var national = SpeciesConverter.GetNational9((ushort)Input.GetProperty("id").GetInt32());
return GameInfo.GetStrings("zh-Hans").specieslist[national];
"""
CHANGE_BALL_SCRIPT = """
var data = Convert.FromHexString(Input.GetProperty("data").GetString()!);
var size = Input.GetProperty("size").GetInt32();
var ec = Input.GetProperty("ec").GetUInt32();
var strings = GameInfo.GetStrings("zh-Hans");
var wanted = Input.GetProperty("ball").GetString();
var ball = string.IsNullOrEmpty(wanted) ? 0 : Array.IndexOf(strings.balllist, wanted);
for (var i = 0; i < data.Length / size; i++)
{
    var pk = new PK9(data[(i * size)..((i + 1) * size)]);
    if (pk.Species == 0 || !pk.ChecksumValid || pk.EncryptionConstant != ec) continue;
    var before = strings.balllist[pk.Ball];
    var name = strings.specieslist[pk.Species];
    if (ball <= 0) return new { index = i, name, ball = before, data = "" };
    pk.Ball = (byte)ball;
    pk.RefreshChecksum();
    var buffer = new byte[size];
    pk.WriteEncryptedDataParty(buffer);
    return new { index = i, name, ball = before, data = Convert.ToHexString(buffer) };
}
return null;
"""

PK8_BATCH_SCRIPT = """
return Input.GetProperty("records").EnumerateArray()
    .Select((record, index) =>
    {
        var pk = new PK8(Convert.FromHexString(record.GetString()!));
        return new
        {
            index,
            species = pk.Species,
            form = pk.Form,
            moves = new[] { pk.Move1, pk.Move2, pk.Move3, pk.Move4 },
            pp = new[] { pk.Move1_PP, pk.Move2_PP, pk.Move3_PP, pk.Move4_PP },
            hp = pk.Stat_HPCurrent,
            maxHp = pk.Stat_HPMax,
            level = pk.CurrentLevel,
            ivs = new[] { pk.IV_HP, pk.IV_ATK, pk.IV_DEF, pk.IV_SPA, pk.IV_SPD, pk.IV_SPE },
            evs = new[] { pk.EV_HP, pk.EV_ATK, pk.EV_DEF, pk.EV_SPA, pk.EV_SPD, pk.EV_SPE },
            // 特性编号 1、2、4 分别是第一特性、第二特性、隐藏特性；名字读不出来（编号是乱的）就给空
            abilityNumber = pk.AbilityNumber,
            abilityName = pk.Ability < GameInfo.GetStrings("zh-Hans").abilitylist.Length
                ? GameInfo.GetStrings("zh-Hans").abilitylist[pk.Ability] : "",
            nature = (int)pk.Nature,
            gender = pk.Gender,
            item = pk.HeldItem,
            // 内存正在改的时候读到的道具编号可能是乱的，超出范围就给空名字，交给校验和去重读
            itemName = pk.HeldItem < GameInfo.GetStrings("zh-Hans").itemlist.Length
                ? GameInfo.GetStrings("zh-Hans").itemlist[pk.HeldItem] : "",
            checksumValid = pk.ChecksumValid,
            encryptionConstant = pk.EncryptionConstant.ToString("X8"),
        };
    })
    .ToArray();
"""

# ---------------------------------------------------------------- 生成样本：宝可梦

# 让 PKHeX 生成样本用的宝可梦。字段缺省的用 PKHeX 的默认值。
BUILD_SCRIPT = """
return Input.GetProperty("specs").EnumerateArray().Select(spec =>
{
    PKM pk = spec.GetProperty("format").GetString() == "pk8" ? new PK8() : new PK9();
    pk.Species = (ushort)spec.GetProperty("species").GetInt32();
    if (pk.Species != 0)
    {
        pk.CurrentLevel = (byte)spec.GetProperty("level").GetInt32();
        pk.Nature = (Nature)spec.GetProperty("nature").GetInt32();
        pk.EncryptionConstant = spec.GetProperty("ec").GetUInt32();
        pk.PID = spec.GetProperty("pid").GetUInt32();
        pk.TID16 = 12345;
        pk.SID16 = 54321;
        pk.Ball = (byte)spec.GetProperty("ball").GetInt32();
        pk.HeldItem = spec.GetProperty("item").GetInt32();
        pk.Move1 = (ushort)spec.GetProperty("moves")[0].GetInt32();
        pk.Move2 = (ushort)spec.GetProperty("moves")[1].GetInt32();
        pk.Move1_PP = 20;
        pk.Move2_PP = 15;
        pk.IV_HP = 31; pk.IV_ATK = 20; pk.IV_DEF = 10; pk.IV_SPA = 5; pk.IV_SPD = 0; pk.IV_SPE = 31;
        pk.EV_HP = 252; pk.EV_SPE = 6;
        if (spec.GetProperty("shiny").GetBoolean()) pk.SetShiny();
        foreach (var mark in spec.GetProperty("marks").EnumerateArray())
            pk.GetType().GetProperty(mark.GetString()!)!.SetValue(pk, true);
        if (pk is PK9 pk9) pk9.Scale = (byte)spec.GetProperty("scale").GetInt32();
        pk.ResetPartyStats();
        pk.RefreshChecksum();
    }
    var buffer = new byte[0x158];
    pk.WriteEncryptedDataParty(buffer);
    return Convert.ToHexString(buffer);
}).ToArray();
"""


def pokemon_spec(format: str, species: int, **overrides: Json) -> dict[str, Json]:
    spec: dict[str, Json] = {
        "format": format,
        "species": species,
        "level": 50,
        "nature": 3,
        "ec": 0x1234ABCD,
        "pid": 0x0BADF00D,
        "ball": 4,
        "item": 0,
        "moves": [33, 45],
        "shiny": False,
        "marks": [],
        "scale": 128,
    }
    spec.update(overrides)
    return spec


def flip_checksum(record_hex: str) -> str:
    """把加密记录里存的校验和改掉（0x06 处，不在加密范围内），记录就成了校验和不对的。"""
    raw = bytearray(bytes.fromhex(record_hex))
    raw[6] ^= 0xFF
    return raw.hex().upper()


# 画面上读到的个体值评价。「最棒」是 31；其余的评价只是个范围，具体数字用旧脚本的值，只检查它不是 31
BEST_IV = "最棒"
NO_ITEM_ON_SCREEN = "-"
GENDERS = {"♂": 0, "♀": 1, "无": 2}
CAPTURES_DIR = SAMPLES_PATH.parent / "samples"


def load_captures(format: str) -> dict[str, dict[str, Json]]:
    """从真机读的宝可梦：samples/<format>-captures.json，按 id 取。"""
    path = CAPTURES_DIR / f"{format}-captures.json"
    return {item["id"]: item for item in json.loads(path.read_text(encoding="utf-8"))["captures"]}


def parse_old(url: str, format: str, records: list[str]) -> list[dict[str, Json]]:
    """用 execute 跑旧的 PK8_BATCH_SCRIPT 原文。

    PK9 没有一样的旧脚本（朱紫只有 OVERWORLD_SCRIPT，字段少），用同一段，只把 new PK8 换成 new PK9：
    两个类都继承 PKM，脚本里用到的属性名一样。
    """
    script = (
        PK8_BATCH_SCRIPT if format == "pk8" else PK8_BATCH_SCRIPT.replace("new PK8(", "new PK9(")
    )
    return execute(url, script, {"records": records})


# 身边宝可梦那个块：块头 5 字节，每格是 PK9 加 3 个 float 的坐标
OVERWORLD_HEADER = 5
OVERWORLD_SLOT = PARTY_SIZE + 12
OVERWORLD_KEY = 0x173304D8


def parse_overworld(url: str, records: list[str]) -> list[dict[str, Json]]:
    """用 execute 跑旧的 OVERWORLD_SCRIPT 原文：把几只 PK9 拼成一个身边宝可梦的块、加密后交给它。

    只有它给 PK9 的体型（scale）。种类是 0 的它会跳过，所以只传有宝可梦的。
    """
    block = bytes(OVERWORLD_HEADER) + b"".join(
        bytes.fromhex(record) + bytes(OVERWORLD_SLOT - PARTY_SIZE) for record in records
    )
    crypted = execute(url, CRYPT_SCRIPT, {"key": OVERWORLD_KEY, "data": block.hex().upper()})
    result = execute(
        url,
        OVERWORLD_SCRIPT,
        {
            "key": OVERWORLD_KEY,
            "data": crypted,
            "header": OVERWORLD_HEADER,
            "slot": OVERWORLD_SLOT,
            "pk_size": PARTY_SIZE,
        },
    )
    return result["pokemon"]


# 查招式编号对应的名字：只是名字表的查询，用来核对画面上的招式名和旧脚本给的招式编号对得上
MOVE_NAMES_SCRIPT = """
var names = GameInfo.GetStrings("zh-Hans").movelist;
return Input.GetProperty("ids").EnumerateArray().Select(id => names[id.GetInt32()]).ToArray();
"""


def pokemon_from_screen(
    old: dict[str, Json], screen: dict[str, Json], move_names: list[str], scale: int | None
) -> dict[str, Json]:
    """真机的宝可梦的标准答案：画面上看得到的字段按画面填，其余的用旧脚本的值，并核对画面和旧脚本不矛盾。

    scale 是体型：PK9 用 OVERWORLD_SCRIPT 的值，PK8 没有体型，约定里是 null。
    """
    assert old["level"] == screen["level"], (old["level"], screen)
    assert old["abilityName"] == screen["ability_name"], (old["abilityName"], screen)
    # 画面上没有道具写的是「-」，PKHeX 的名字表里第 0 项是「(无)」，这时名字用旧脚本的
    no_item = screen["item_name"] == NO_ITEM_ON_SCREEN
    item_name = old["itemName"] if no_item else screen["item_name"]
    assert (old["item"] == 0) == no_item and old["itemName"] == item_name, (old, screen)
    assert old["hp"] == screen["hp"] and old["maxHp"] == screen["max_hp"], (old, screen)
    assert old["pp"] == screen["pp"], (old["pp"], screen)
    assert move_names == screen["moves"], (move_names, screen["moves"])
    assert old["gender"] == GENDERS[screen["gender"]], (old["gender"], screen)
    ivs = []
    for grade, value in zip(screen["iv_grades"], old["ivs"], strict=True):
        assert (grade == BEST_IV) == (value == 31), (grade, value)
        ivs.append(31 if grade == BEST_IV else value)
    return {
        "species": old["species"],
        "form": old["form"],
        "name": screen["name"],
        "shiny": screen["shiny"],
        "ec": int(old["encryptionConstant"], 16),
        "level": screen["level"],
        "gender": GENDERS[screen["gender"]],
        "nature": screen["nature"],
        "nature_id": old["nature"],
        "ability_number": old["abilityNumber"],
        "ability_name": screen["ability_name"],
        "item": old["item"],
        "item_name": item_name,
        "ball": screen["ball"],
        "moves": old["moves"],
        "pp": screen["pp"],
        "hp": screen["hp"],
        "max_hp": screen["max_hp"],
        "ivs": ivs,
        "evs": old["evs"],
        "ribbons": screen["ribbons"],
        "affixed_ribbon": screen["affixed_ribbon"],
        "scale": scale,
        "checksum_valid": old["checksumValid"],
    }


def check_overworld(
    old: dict[str, Json], overworld: dict[str, Json], screen: dict[str, Json]
) -> None:
    """PK9 两段旧脚本、画面三方核对：种类、形态、加密常数、个体值、闪光、性格名对得上。"""
    assert overworld["species"] == old["species"] and overworld["form"] == old["form"], (
        old,
        overworld,
    )
    assert overworld["ec"] == int(old["encryptionConstant"], 16), (old, overworld)
    assert overworld["ivs"] == old["ivs"], (old, overworld)
    assert overworld["shiny"] == screen["shiny"] and overworld["nature"] == screen["nature"], (
        overworld,
        screen,
    )
    assert overworld["name"] == screen["name"], (overworld, screen)


def empty_slot_from_old(old: dict[str, Json]) -> dict[str, Json]:
    """空格子：画面上什么都没有，只有旧脚本读得出的字段有标准答案；没有证章、奖章，也没戴。"""
    return {
        "species": old["species"],
        "form": old["form"],
        "ec": int(old["encryptionConstant"], 16),
        "level": old["level"],
        "gender": old["gender"],
        "nature_id": old["nature"],
        "ability_number": old["abilityNumber"],
        "ability_name": old["abilityName"],
        "item": old["item"],
        "item_name": old["itemName"],
        "moves": old["moves"],
        "pp": old["pp"],
        "hp": old["hp"],
        "max_hp": old["maxHp"],
        "ivs": old["ivs"],
        "evs": old["evs"],
        "ribbons": "",
        "affixed_ribbon": "",
        "checksum_valid": old["checksumValid"],
    }


# 空格子画面上什么都没有：名字、闪光、性格名、球没有标准答案
EMPTY_UNCHECKED = [f"pokemon[].{name}" for name in ("name", "shiny", "nature", "ball")]


def pk8_parse_samples(url: str) -> list[dict[str, Json]]:
    """PK8：盾的盒子 1 里的力壮鸡、咚咚鼠（都是闪光、没有奖章），一个空格子，一只改掉校验和的。"""
    captures = load_captures("pk8")
    combusken, dedenne, empty = captures["combusken"], captures["dedenne"], captures["empty"]
    broken_record = flip_checksum(combusken["record"])
    old = parse_old(
        url, "pk8", [combusken["record"], dedenne["record"], empty["record"], broken_record]
    )
    move_names = [execute(url, MOVE_NAMES_SCRIPT, {"ids": item["moves"]}) for item in old]
    # 校验和不对的那只改的只是校验和，其余字段和原来的一样
    broken = {
        **pokemon_from_screen(old[0], combusken["screen"], move_names[0], None),
        "checksum_valid": old[3]["checksumValid"],
    }
    assert broken["checksum_valid"] is False
    return [
        {
            "name": "pokemon/parse PK8 两只（真机盒子 1 的力壮鸡、咚咚鼠，都是闪光）",
            "path": "/api/v1/pokemon/parse",
            "request": {"format": "pk8", "records": [combusken["record"], dedenne["record"]]},
            "expected": {
                "pokemon": [
                    pokemon_from_screen(old[0], combusken["screen"], move_names[0], None),
                    pokemon_from_screen(old[1], dedenne["screen"], move_names[1], None),
                ]
            },
            "screenshots": combusken["screenshots"] + dedenne["screenshots"],
        },
        {
            "name": "pokemon/parse PK8 空格子（真机盒子 1 的空格）",
            "path": "/api/v1/pokemon/parse",
            "request": {"format": "pk8", "records": [empty["record"]]},
            # PK8 没有体型，约定里是 null
            "expected": {"pokemon": [{**empty_slot_from_old(old[2]), "scale": None}]},
            "unchecked": EMPTY_UNCHECKED,
            "screenshots": empty["screenshots"],
        },
        {
            "name": "pokemon/parse PK8 校验和不对（力壮鸡改掉校验和的一个字节）",
            "path": "/api/v1/pokemon/parse",
            "request": {"format": "pk8", "records": [broken_record]},
            "expected": {"pokemon": [broken]},
            "screenshots": combusken["screenshots"],
        },
    ]


def pk9_parse_samples(url: str) -> list[dict[str, Json]]:
    """PK9：朱紫盒子里的斯魔茶（闪光、拂晓之证）、铁包袱（闪光、两个证章）、达克莱伊（不闪、经典奖章），一个空格子。"""
    captures = load_captures("pk9")
    ids = ["sinistcha", "ironbundle", "darkrai"]
    records = [captures[i]["record"] for i in ids]
    empty = captures["empty"]
    old = parse_old(url, "pk9", [*records, empty["record"]])
    overworld = parse_overworld(url, records)
    expected = []
    for i, item in enumerate(ids):
        screen = captures[item]["screen"]
        check_overworld(old[i], overworld[i], screen)
        move_names = execute(url, MOVE_NAMES_SCRIPT, {"ids": old[i]["moves"]})
        expected.append(pokemon_from_screen(old[i], screen, move_names, overworld[i]["scale"]))
    return [
        {
            "name": "pokemon/parse PK9 三只（真机的斯魔茶闪光带拂晓之证、铁包袱闪光带两个证章、达克莱伊不闪带经典奖章）",
            "path": "/api/v1/pokemon/parse",
            "request": {"format": "pk9", "records": records},
            "expected": {"pokemon": expected},
            "screenshots": [shot for item in ids for shot in captures[item]["screenshots"]],
        },
        {
            "name": "pokemon/parse PK9 空格子（真机盒子 3 的空格）",
            "path": "/api/v1/pokemon/parse",
            "request": {"format": "pk9", "records": [empty["record"]]},
            "expected": {"pokemon": [empty_slot_from_old(old[3])]},
            # OVERWORLD_SCRIPT 跳过种类是 0 的，体型没有旧脚本的值
            "unchecked": [*EMPTY_UNCHECKED, "pokemon[].scale"],
            "screenshots": empty["screenshots"],
        },
    ]


def set_ball_samples(url: str) -> list[dict[str, Json]]:
    ec = 0x1234ABCD
    record = execute(url, BUILD_SCRIPT, {"specs": [pokemon_spec("pk9", 1013, ec=ec)]})[0]
    old = execute(
        url, CHANGE_BALL_SCRIPT, {"data": record, "size": PARTY_SIZE, "ec": ec, "ball": "究极球"}
    )
    return [
        {
            "name": "pokemon/set_ball PK9 改成究极球",
            "path": "/api/v1/pokemon/set_ball",
            "request": {"format": "pk9", "data": record, "ball": "究极球"},
            "expected": {"data": old["data"]},
        }
    ]


def crypt_samples(url: str) -> list[dict[str, Json]]:
    key = 0xDEADBEEF
    data = bytes(range(256)).hex().upper()
    crypted = execute(url, CRYPT_SCRIPT, {"key": key, "data": data})
    back = execute(url, CRYPT_SCRIPT, {"key": key, "data": crypted})
    return [
        {
            "name": "block/crypt 一段任意字节",
            "path": "/api/v1/block/crypt",
            "request": {"key": key, "data": data},
            "expected": {"data": crypted},
        },
        {
            "name": "block/crypt 同一个 key 再做一次变回原样",
            "path": "/api/v1/block/crypt",
            "request": {"key": key, "data": crypted},
            "expected": {"data": back},
        },
    ]


def species_samples(url: str) -> list[dict[str, Json]]:
    name = "斯魔茶"
    internal = execute(url, SPECIES_ID_SCRIPT, {"name": name})
    by_internal = execute(url, SPECIES_NAME_SCRIPT, {"id": internal})
    missing = execute(url, SPECIES_ID_SCRIPT, {"name": "不存在的宝可梦"})
    # 旧脚本里没有全国编号，也没有别的独立来源，这一项不比
    unchecked = ["species.national"]
    return [
        {
            "name": "sv/species 斯魔茶按名字",
            "path": "/api/v1/sv/species",
            "request": {"name": name},
            "expected": {"species": {"name": name, "internal": internal}},
            "unchecked": unchecked,
        },
        {
            "name": "sv/species 斯魔茶按内部编号",
            "path": "/api/v1/sv/species",
            "request": {"internal": internal},
            "expected": {"species": {"name": by_internal, "internal": internal}},
            "unchecked": unchecked,
        },
        {
            "name": "sv/species 不存在的名字",
            "path": "/api/v1/sv/species",
            "request": {"name": "不存在的宝可梦"},
            "expected": {"species": missing},
        },
    ]


SAMPLE_BUILDERS: list[Callable[[str], list[dict[str, Json]]]] = [
    pk8_parse_samples,
    pk9_parse_samples,
    set_ball_samples,
    crypt_samples,
    species_samples,
]


def record(url: str) -> int:
    samples = [sample for build in SAMPLE_BUILDERS for sample in build(url)]
    SAMPLES_PATH.write_text(
        json.dumps(samples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"写了 {len(samples)} 条到 {SAMPLES_PATH}")
    return 0


def main() -> int:
    args = sys.argv[1:]
    recording = "--record" in args
    urls = [arg for arg in args if arg != "--record"]
    url = (urls[0] if urls else DEFAULT_URL).rstrip("/")
    return record(url) if recording else check(url)


if __name__ == "__main__":
    sys.exit(main())
