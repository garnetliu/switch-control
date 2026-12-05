"""control_switch.games.swsh.lair.samples：破解的机器跑脚本时，把要看画面的那一刻的截图和内存读到的值存下来。

文件存在 runs/samples/swsh-lair/{kind}/{时间}.png，答案存成同名的 .json。
GameConfig.root 指到临时目录（并把当前目录也换过去），不会写进仓库。
"""

import importlib
import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import cv2
import numpy as np
import pytest

from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.session import LairSession

samples: ModuleType = importlib.import_module("control_switch.games.swsh.lair.samples")

SessionFactory = Callable[..., LairSession]


@pytest.fixture
def samples_root(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """仓库根目录换成临时目录，返回 runs/samples/swsh-lair。"""
    monkeypatch.setattr(GameConfig, "root", tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path / "runs" / "samples" / "swsh-lair"


@pytest.fixture
def screenshot() -> bytes:
    """4x2 像素的纯灰色 PNG：假 Screen 给的截图。"""
    ok, encoded = cv2.imencode(".png", np.full((2, 4, 3), 128, np.uint8))
    assert ok
    return encoded.tobytes()


def test_collect_samples_is_off_by_default() -> None:
    """GameConfig.collect_samples 默认是 False。"""
    assert GameConfig.collect_samples is False


def test_record_writes_nothing_when_collect_samples_is_off(
    make_lair_session: SessionFactory, samples_root: Path, screenshot: bytes
) -> None:
    """collect_samples 是 False：record 什么文件都不写（连目录也不建）。"""
    sw = make_lair_session([screenshot])
    samples.record(sw, "rentals", ["a", "b", "c"])
    assert not samples_root.exists()


def test_record_writes_picture_and_json_when_collect_samples_is_on(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    samples_root: Path,
    screenshot: bytes,
) -> None:
    """collect_samples 是 True：在 {kind} 目录下存一张 .png（是当前画面）和同名的 .json（内容是 answer）。"""
    monkeypatch.setattr(GameConfig, "collect_samples", True)
    sw = make_lair_session([screenshot])
    samples.record(sw, "rentals", ["a", "b", "c"])
    files = sorted((samples_root / "rentals").iterdir())
    assert [file.suffix for file in files] == [".json", ".png"]
    assert files[0].stem == files[1].stem
    assert json.loads(files[0].read_text(encoding="utf-8")) == ["a", "b", "c"]
    saved = cv2.imread(str(files[1]))
    assert saved is not None
    assert saved.shape == (2, 4, 3)
    assert int(saved.mean()) == 128


def test_record_puts_each_kind_in_its_own_folder(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    samples_root: Path,
    screenshot: bytes,
) -> None:
    """kind 不一样，存的目录就不一样：kind 是什么，目录就叫什么。"""
    monkeypatch.setattr(GameConfig, "collect_samples", True)
    sw = make_lair_session([screenshot])
    samples.record(sw, "opponent", "fraxure")
    assert len(list((samples_root / "opponent").glob("*.png"))) == 1
    assert json.loads(next((samples_root / "opponent").glob("*.json")).read_text("utf-8")) == (
        "fraxure"
    )
    assert not (samples_root / "rentals").exists()
