"""启动方式：swsh/lair-samples 这个脚本名带采样本启动，swsh/lair 不带。

两个脚本的步骤、起点、需要的设备、Title ID 一样；区别只在 SESSION 建出来的 session 里放的采样本接口：
swsh/lair 是空实现 NoSamples，swsh/lair-samples 是 SampleCollector。
"""

import importlib
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from control_switch.device import Devices
from control_switch.games.registry import SCRIPTS, load_script
from control_switch.games.swsh.lair.session import LairSession
from control_switch.settings import build_settings


def collector_module() -> ModuleType:
    """lair/sample_collector.py 这个模块（用到的时候才导入，实现没做时只有用到它的用例失败）。"""
    return importlib.import_module("control_switch.games.swsh.lair.sample_collector")


SAMPLING = "swsh/lair-samples"
README = Path(__file__).resolve().parents[4] / "src/control_switch/games/swsh/lair/README.md"


def samples_module() -> ModuleType:
    """lair/samples.py 这个模块（接口 Samples 和空实现 NoSamples 在这里，用到的时候才导入）。"""
    return importlib.import_module("control_switch.games.swsh.lair.samples")


def build_session(script: ModuleType, make_screen: Any, controller: Any, make_memory: Any) -> Any:
    """用脚本的 SESSION 建一个 session（假设备）。"""
    devices = Devices(make_screen([b"blank"]), controller, make_memory())
    return script.SESSION(build_settings({}), devices)


def test_sampling_script_name_is_registered() -> None:
    """脚本表里有 swsh/lair-samples，swsh/lair 还在。"""
    assert SAMPLING in SCRIPTS
    assert "swsh/lair" in SCRIPTS


def test_sampling_script_shares_steps_start_requires_and_title_ids_with_lair() -> None:
    """swsh/lair-samples 的 STEPS、START、REQUIRES、TITLE_IDS 和 swsh/lair 一样。"""
    lair = load_script("swsh/lair")
    sampling = load_script(SAMPLING)
    assert sampling.STEPS == lair.STEPS
    assert sampling.START == lair.START
    assert sampling.REQUIRES == lair.REQUIRES
    assert sampling.TITLE_IDS == lair.TITLE_IDS


def test_sampling_script_session_holds_sample_collector(
    lair_root: Path,
    make_screen: Callable[..., Any],
    controller: Any,
    make_memory: Callable[..., Any],
) -> None:
    """带采样启动：SESSION 建出来是 LairSession，里面的采样本接口是 SampleCollector。"""
    sw = build_session(load_script(SAMPLING), make_screen, controller, make_memory)
    assert isinstance(sw, LairSession)
    assert isinstance(sw.samples, collector_module().SampleCollector)


def test_lair_script_session_holds_no_samples(
    lair_root: Path,
    make_screen: Callable[..., Any],
    controller: Any,
    make_memory: Callable[..., Any],
) -> None:
    """不带采样启动（swsh/lair）：session 里的采样本接口是空实现 NoSamples。"""
    sw = build_session(load_script("swsh/lair"), make_screen, controller, make_memory)
    assert isinstance(sw.samples, samples_module().NoSamples)


def test_readme_documents_sampling_launch_and_not_collect_samples() -> None:
    """lair/README.md 写了 swsh/lair-samples 这个启动方式，不再有 collect_samples 的说法。"""
    text = README.read_text(encoding="utf-8")
    assert SAMPLING in text
    assert "collect_samples" not in text


FORBIDDEN_IN_FLOW = (
    "collect_samples",
    "sample_collector",
    "SampleCollector",
    "NoSamples",
    "isinstance(sw.samples",
    "hasattr(sw.samples",
)


@pytest.mark.parametrize("name", ["readers.py", "steps"])
def test_flow_code_does_not_decide_which_samples_implementation_is_in_use(name: str) -> None:
    """流程代码（readers.py、steps/ 下所有文件）里不出现 collect_samples、sample_collector、SampleCollector、NoSamples，
    也没有 isinstance(sw.samples、hasattr(sw.samples：只依赖 sw.samples 的接口，不判断开关、不认具体的类。
    """
    path = README.parent / name
    files = [path] if path.is_file() else sorted(path.glob("*.py"))
    assert files
    for file in files:
        text = file.read_text(encoding="utf-8")
        for word in FORBIDDEN_IN_FLOW:
            assert word not in text, f"{file.name} 里有 {word}"
