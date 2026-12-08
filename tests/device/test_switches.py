"""control_switch.device.switches：从 switches.toml 读机器配置，拼成 Machine。

Machine.from_table 直接传一台机器的配置；Machine.load 读 tmp_path 下写好的 toml 文件。
"""

from pathlib import Path

import pytest
import tomlkit

import control_switch
from control_switch.device.switches import Machine, SwitchesError

# WiFi 连 botbase 必须写 ip 和 port：不关心这两项的用例都用这份
WIFI: dict[str, object] = {"ip": "192.168.1.2", "port": 6000}

SWITCHES = """\
# 机器
[switch.living]
connection = "wifi"
mac = "aa:bb:cc:dd:ee:ff"
ip = "192.168.1.2"
port = 6000

[switch.lite]
screen = "capture"
controller = "serial"
serial_port = "/dev/cu.usbserial-1"
memory = "none"
"""


@pytest.fixture
def switches(tmp_path: Path) -> Path:
    """tmp_path 下写好的 switches.toml：两台机器。"""
    path = tmp_path / "switches.toml"
    path.write_text(SWITCHES, encoding="utf-8")
    return path


# ---------- Machine.from_table ----------


def test_defaults_when_only_required_values_are_written() -> None:
    """只写了 WiFi 要的 ip 和 port：三项设备都是 botbase，connection 是 wifi，其余是默认值或 None。"""
    machine = Machine.from_table(WIFI, switch="living")
    assert machine.switch == "living"
    assert machine.screen == "botbase"
    assert machine.controller == "botbase"
    assert machine.memory == "botbase"
    assert machine.connection == "wifi"
    assert machine.ip == "192.168.1.2"
    assert machine.port == 6000
    assert machine.serial_port is None
    assert machine.serial_baud == 9600
    assert machine.capture_device == 0


def test_choice_value_is_case_insensitive() -> None:
    """screen = "Capture"：得到小写的 capture。"""
    assert Machine.from_table({**WIFI, "screen": "Capture"}).screen == "capture"


@pytest.mark.parametrize(
    ("key", "value", "allowed"),
    [
        ("screen", "hdmi", ("botbase", "capture")),
        ("controller", "usb", ("botbase", "serial")),
        ("memory", "yes", ("botbase", "none")),
        ("connection", "bt", ("wifi", "usb")),
    ],
)
def test_unknown_choice_raises_naming_machine_key_and_allowed_values(
    key: str, value: str, allowed: tuple[str, ...]
) -> None:
    """可选值写错：抛 SwitchesError，报错里有机器名、项名、写的值和可以写的值。"""
    with pytest.raises(SwitchesError) as error:
        Machine.from_table({**WIFI, key: value}, switch="living")
    message = str(error.value)
    assert "[switch.living]" in message
    assert key in message
    assert value in message
    for option in allowed:
        assert option in message


def test_unknown_key_raises_naming_it() -> None:
    """写了不认识的项（拼错的 contoller）：抛 SwitchesError，报错里有这一项。"""
    with pytest.raises(SwitchesError, match="contoller"):
        Machine.from_table({**WIFI, "contoller": "serial"})


def test_mac_key_is_allowed() -> None:
    """mac 只给 scripts/find_switch.py 找 ip 时照着填，写了不算不认识的项，也不读进 Machine。"""
    machine = Machine.from_table({**WIFI, "mac": "aa:bb:cc:dd:ee:ff"})
    assert machine.ip == "192.168.1.2"


def test_integer_values_are_kept() -> None:
    """port、serial_baud、capture_device 写了整数：原样得到。"""
    machine = Machine.from_table(
        {"ip": "192.168.1.2", "port": 6001, "serial_baud": 115200, "capture_device": 2}
    )
    assert machine.port == 6001
    assert machine.serial_baud == 115200
    assert machine.capture_device == 2


@pytest.mark.parametrize("key", ["port", "serial_baud", "capture_device"])
@pytest.mark.parametrize("value", ["6000", -1, True])
def test_invalid_integer_raises_naming_key(key: str, value: object) -> None:
    """整数项写成文字、负数或 true：抛 SwitchesError，报错里有这一项。"""
    with pytest.raises(SwitchesError, match=key):
        Machine.from_table({**WIFI, key: value})


def test_text_values_are_kept_and_empty_is_none() -> None:
    """ip、serial_port 写了值：原样得到；写空字符串和没写一样是 None（USB 连接不要 ip）。"""
    machine = Machine.from_table(
        {"connection": "usb", "ip": "192.168.1.2", "serial_port": "/dev/cu.usbserial-1"}
    )
    assert machine.ip == "192.168.1.2"
    assert machine.serial_port == "/dev/cu.usbserial-1"
    assert Machine.from_table({"connection": "usb", "ip": ""}).ip is None


def test_text_value_that_is_not_string_raises() -> None:
    """ip 写成数字：抛 SwitchesError，报错里有 ip。"""
    with pytest.raises(SwitchesError, match="ip"):
        Machine.from_table({"ip": 192, "port": 6000})


# ---------- 选了某种设备就必须写的项 ----------


def test_wifi_botbase_without_ip_raises_naming_ip() -> None:
    """用 WiFi 连 botbase 没写 ip：抛 SwitchesError，报错里有机器名和 ip。"""
    with pytest.raises(SwitchesError, match=r"\[switch\.living\].*ip"):
        Machine.from_table({"port": 6000}, switch="living")


def test_wifi_botbase_without_port_raises_naming_port() -> None:
    """用 WiFi 连 botbase 没写 port：抛 SwitchesError，报错里有 port。"""
    with pytest.raises(SwitchesError, match="port"):
        Machine.from_table({"ip": "192.168.1.2"}, switch="living")


def test_usb_botbase_does_not_need_ip_and_port() -> None:
    """用 USB 连 botbase：不写 ip 和 port 也行。"""
    machine = Machine.from_table({"connection": "usb"})
    assert machine.ip is None
    assert machine.port is None


def test_wifi_does_not_need_ip_when_botbase_is_not_used() -> None:
    """取图用采集卡、按键用单片机、内存是 none（一样都不用 botbase）：connection 是 wifi 也不用写 ip 和 port。"""
    machine = Machine.from_table(
        {"screen": "capture", "controller": "serial", "memory": "none", "serial_port": "/dev/x"}
    )
    assert machine.uses_botbase is False


def test_serial_controller_without_serial_port_raises_naming_serial_port() -> None:
    """controller 是 serial 没写 serial_port：抛 SwitchesError，报错里有 serial_port。"""
    with pytest.raises(SwitchesError, match="serial_port"):
        Machine.from_table({**WIFI, "controller": "serial"}, switch="lite")


@pytest.mark.parametrize(
    ("table", "expected"),
    [
        (
            {"screen": "capture", "controller": "serial", "memory": "none", "serial_port": "/x"},
            False,
        ),
        ({"screen": "capture", "controller": "serial", "serial_port": "/x", **WIFI}, True),
        ({"controller": "serial", "memory": "none", "serial_port": "/x", **WIFI}, True),
        ({"screen": "capture", "memory": "none", **WIFI}, True),
        (dict(WIFI), True),
    ],
)
def test_uses_botbase_when_any_of_screen_controller_memory_is_botbase(
    table: dict[str, object], expected: bool
) -> None:
    """取图、按键、内存里有任何一样是 botbase：uses_botbase 为真；一样都不是才为假。"""
    assert Machine.from_table(table).uses_botbase is expected


# ---------- Machine.load：读文件 ----------


def test_load_reads_machine_by_name(switches: Path) -> None:
    """按机器名读 living：switch 是 living，connection 是 wifi，port 是 6000。"""
    machine = Machine.load("living", switches)
    assert machine.switch == "living"
    assert machine.connection == "wifi"
    assert machine.ip == "192.168.1.2"
    assert machine.port == 6000


def test_load_reads_the_other_machine_in_the_same_file(switches: Path) -> None:
    """按机器名读 lite：screen 是 capture，controller 是 serial，memory 是 none。"""
    machine = Machine.load("lite", switches)
    assert (machine.screen, machine.controller, machine.memory) == ("capture", "serial", "none")
    assert machine.serial_port == "/dev/cu.usbserial-1"


def test_load_with_missing_machine_raises_listing_machines(switches: Path) -> None:
    """没有这台机器：抛 SwitchesError，报错里有这台机器和已经写了的机器。"""
    with pytest.raises(SwitchesError) as error:
        Machine.load("bedroom", switches)
    message = str(error.value)
    assert "[switch.bedroom]" in message
    assert "living" in message
    assert "lite" in message


def test_load_missing_file_raises(tmp_path: Path) -> None:
    """文件不存在：抛 SwitchesError。"""
    with pytest.raises(SwitchesError):
        Machine.load("living", tmp_path / "switches.toml")


def test_load_broken_toml_raises(tmp_path: Path) -> None:
    """文件不是合法的 TOML：抛 SwitchesError，报错里说格式不对。"""
    path = tmp_path / "switches.toml"
    path.write_text("[switch.living\n", encoding="utf-8")
    with pytest.raises(SwitchesError, match="格式不对"):
        Machine.load("living", path)


def test_load_without_path_reads_machine_file(
    switches: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """不给路径时读 Machine.FILE 指的文件。"""
    monkeypatch.setattr(Machine, "FILE", switches)
    assert Machine.load("living").switch == "living"


def test_default_file_is_switches_toml_in_the_package() -> None:
    """Machine.FILE 是包目录下的 switches.toml（每台电脑自己写，不进 git）。"""
    assert Machine.FILE == Path(control_switch.__file__).resolve().parent / "switches.toml"


def test_example_file_next_to_machine_file_is_valid_toml() -> None:
    """同目录的示例 switches.example.toml 是合法的 TOML（例子都注释掉了，读出来不报错）。"""
    example = Machine.FILE.with_name("switches.example.toml")
    tomlkit.parse(example.read_text(encoding="utf-8"))
