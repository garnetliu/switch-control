"""采样本：破解的机器跑脚本时，把要看画面的那一刻截图和内存读到的值一起存下来，当看画面的标准答案。

用 swsh/lair-samples 启动时 session 里放的是 SampleCollector。样本存在 runs/samples/swsh-lair/{kind}/{时间}.png，
答案存成同名的 .json。六种样本和答案的格式：
- rentals/：选宝可梦界面的截图（左下角对话框消失之后）。三只租借宝可梦的 name_id 列表。
- battle/：战斗菜单出来时的截图。{"team": [[name_id, 血量比例] × 4，第一只是自己], "opponent": 对手的 name_id,
  "num_caught": 这时已抓到几只, "boss": 这一局的首领}。队伍读完先存，对手读完补进 opponent。
- moves/：按 A 打开的招式菜单的截图。自己四个招式剩的 PP（整数列表）。
- opponent_list/：按 Y 打开的宝可梦列表（上面一张对手的卡片，卡片上有对手的小图标）。
  答案是 {"opponent": 对手的 name_id, "type_ids": 对手的属性}。
- ore/：和科学家对话时右上角显示着极矿石数量的截图。极矿石数量（整数）。
- route_map/{时间}/：一局开场镜头往上移动时截到的每一帧（001.png、002.png……，按截到的先后），
  共用一个 answer.json：{"type": 地图类型, "rows": {"1": [[节点 1 的属性（宝可梦的一到两个属性，地图上标的是其中一个）], ...],
  "2": ..., "3": ...}, "boss": [首领的属性], "boss_name": 首领的 name_id}。截到的帧先放在内存里，路线图出现之后一起写，不拖慢截图。
为了截图多按的 A、Y、B 都在这里。样本只是收集素材，菜单没等到、没打开都只记警告，不影响脚本往下跑。
"""

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

from control_switch.actions import capture
from control_switch.verify import ImageChecker

from . import battle_menus, screen_battle, screen_readers
from .session import LairSession
from .team_status import TeamStatus


@dataclass(frozen=True)
class Sample:
    """存下来的一个样本：存的那张截图，和答案 .json 文件的位置。"""

    image: ImageChecker
    answer_path: Path


class SampleCollector:
    """把每个时刻的截图和答案存成样本。"""

    def __init__(self) -> None:
        # 这一场刚存下的 battle 样本：读完队伍存下，读完对手补上对手
        self._battle_sample: Sample | None = None
        # 这一局开场镜头截到的帧，路线图出现时一起写
        self._route_frames: list[ImageChecker] = []

    def note_ore(self, sw: LairSession, image: ImageChecker) -> None:
        screen_readers.note_ore(sw, image)

    def rentals(self, sw: LairSession, name_ids: list[str]) -> None:
        screen_readers.wait_rental_dialog_gone(sw)
        self._record(sw, "rentals", name_ids)

    def battle_team(self, sw: LairSession, status: TeamStatus) -> None:
        image = screen_battle.wait_battle_screen(sw)
        answer = {
            "team": status.team,
            "opponent": None,
            "num_caught": sw.game.num_caught,
            "boss": sw.game.boss,
        }
        self._battle_sample = self._record(sw, "battle", answer, image)
        if not battle_menus.battle_menu_shown(sw, image):
            logging.warning("现在不在战斗菜单上，不存 moves 样本")
            return
        moves_image = screen_battle.open_move_list(sw)
        if moves_image is None:
            logging.warning("招式列表没打开，不存 moves 样本")
            return
        self._record(sw, "moves", status.own_pp, moves_image)
        try:
            screen_battle.close_move_list(sw)
        except TimeoutError as error:
            logging.warning(str(error))

    def battle_opponent(self, sw: LairSession, name_id: str) -> None:
        sample = self._battle_sample
        if sample is None:
            return
        self._add_to_answer(sample, "opponent", name_id)
        self._battle_sample = None
        list_image = screen_battle.open_opponent_list(sw)
        if list_image is None:
            logging.warning("宝可梦列表没打开，不存 opponent_list 样本")
            return
        answer = {"opponent": name_id, "type_ids": sw.data.pokemon_object(name_id).type_ids}
        self._record(sw, "opponent_list", answer, list_image)
        try:
            screen_battle.close_opponent_screens(sw)
        except TimeoutError as error:
            logging.warning(str(error))

    def ore(self, sw: LairSession, count: int) -> None:
        shown = screen_readers.take_ore_screen(sw)
        if shown is not None:
            self._record(sw, "ore", count, shown)

    def route_frame(self, sw: LairSession, image: ImageChecker) -> None:
        # 答案是按 seed 算的，没破解的机器没有，不存
        if sw.has_memory:
            self._route_frames.append(image)

    def route_scan_done(self, sw: LairSession) -> None:
        frames, self._route_frames = self._route_frames, []
        maps = sw.game.maps
        if not frames or maps is None:
            logging.warning("没有截到开场镜头的帧或者没有路线图，不存 route_map 样本")
            return
        rentals = sw.data.rental_pokemon()
        answer = {
            "type": maps["type"],
            "rows": {
                row: [rentals[node["encounter"]]["type_ids"] for node in nodes]
                for row, nodes in maps["rows"].items()
            },
            "boss": sw.data.pokemon_object(sw.game.boss).type_ids,
            "boss_name": sw.game.boss,
        }
        directory = sw.config.root / "runs" / "samples" / "swsh-lair" / "route_map"
        directory = directory / time.strftime("%Y%m%d-%H%M%S")
        directory.mkdir(parents=True, exist_ok=True)
        for number, frame in enumerate(frames, start=1):
            frame.save(str(directory / f"{number:03d}.png"))
        (directory / "answer.json").write_text(
            json.dumps(answer, ensure_ascii=False), encoding="utf-8"
        )
        logging.info(f"存了样本 route_map：{directory}，{len(frames)} 帧")

    @staticmethod
    def _record(
        sw: LairSession, kind: str, answer: object, image: ImageChecker | None = None
    ) -> Sample:
        """截一张当前画面存成 {kind}/{时间}.png，answer 存成同名的 .json，返回存下的样本。

        answer 要能转成 JSON。已经截到那一刻的图就用 image 传进来，不再重新截。
        """
        directory = sw.config.root / "runs" / "samples" / "swsh-lair" / kind
        directory.mkdir(parents=True, exist_ok=True)
        stem = time.strftime("%Y%m%d-%H%M%S")
        image = image or capture(sw, f"样本 {kind}")
        image.save(str(directory / f"{stem}.png"))
        answer_path = directory / f"{stem}.json"
        answer_path.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
        logging.info(f"存了样本 {kind}：{directory / stem}.png")
        return Sample(image, answer_path)

    @staticmethod
    def _add_to_answer(sample: Sample, key: str, value: object) -> None:
        """给已经存下的样本的答案（JSON 对象）补一项：答案要等后面的读取才有时用。"""
        answer = json.loads(sample.answer_path.read_text(encoding="utf-8"))
        answer[key] = value
        sample.answer_path.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
