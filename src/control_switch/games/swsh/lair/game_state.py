"""一局冒险的运行状态，用 YAML 保存快照，用于 keep path 和断线后恢复。"""

import logging
import os
import time
from pathlib import Path
from typing import cast

from ruamel.yaml import YAML

from control_switch.verify import ImageChecker

from .game_config import GameConfig
from .map import Maps
from .snapshot import MAX_LIVES, Choice, GameStateSnapshot, Shiny


class GameState:
    def __init__(self, config: GameConfig, state_file: Path, keep_path: bool = False):
        self._config = config
        # 这台机器的状态文件
        self.state_file = state_file
        self._keep_path = keep_path
        self._yaml = YAML()
        state = self._load()
        if state is None:
            state = GameStateSnapshot(
                boss=cast(str, self._config.boss),
                lock_path=False,
                seed=None,
                rental_pool=[],
                candidates=[],
                maps=None,
                lock_pokemon_index=None,
                lock_results=[],
                path_results=[],
                caught_total=0,
                shinies=[],
                dynite_ore=0,
                ore_known=False,
                team=[],
                num_caught=0,
                caught=[],
                faints=[],
                fielded=[],
                choices=[],
                planned=[],
                route_score=0.0,
                stage_score=0.0,
                boss_score=0.0,
                balls={},
                started=0.0,
                unspecified=False,
            )
        self.boss: str = state.get("boss", self._config.boss)  # boss 可能在 config 里没设置
        # 锁定了这张图（keep path）：select_pokemon 决定锁定时设成 True，解锁或带走闪光时设回 False。
        # join 看到 seed 一样并且锁定了才沿用路线，崩溃或手动重启时 seed 也一样，但不算 keep path
        self.lock_path = state.get("lock_path", False)
        self.seed: int | None = state.get("seed")
        # seed 对应的 6 只租借候选；初始界面从里面连续取 3 只，通常是前 3 只
        self.rental_pool: list[str] = state.get("rental_pool", [])
        # 选初始界面从内存读到的 3 只，顺序和屏幕上一致
        self.candidates: list[str] = state.get("candidates", [])
        # 地图：type（2x3 / 3x2 / 2x2）、每层节点（col + type）、选中的路线、当前走到第几个
        self.maps: Maps | None = state.get("maps")
        # 选的租借宝可梦在三个候选里的下标
        self.lock_pokemon_index: int | None = state.get("lock_pokemon_index")
        # 刷这只 boss 以来每一局的胜负，换 boss 才清掉；长度就是战报里的第几轮
        self.lock_results: list[bool] = state.get("lock_results", [])
        # 锁定这张图以来每一局的胜负，锁定的那一局算第 1 局，用来判断要不要解锁
        self.path_results: list[bool] = state.get("path_results", [])
        # 刷这只 boss 以来一共抓到多少只、出了哪些闪光，换 boss 才清掉；用来算闪率。
        # 抓到 boss 的次数就是 lock_results 里赢的局数
        self.caught_total: int = state.get("caught_total", 0)
        self.shinies: list[Shiny] = state.get("shinies", [])
        # 极矿石的数量，join 开头（_prepare_run）每一局读一次。没读到过（没破解的机器只在锁定后交罚款那段对话里才看得到）
        # 不知道有多少，不能当成 0 个：ore_known 是 False，dynite_ore 是起始的 0。旧存档里的数量都是读到过的
        self._dynite_ore: int = state.get("dynite_ore", 0)
        self.ore_known: bool = state.get("ore_known", "dynite_ore" in state)
        # 队伍名字和 hp，第一个是自己
        self.team: list[tuple[str, float]] = [
            cast(tuple[str, float], tuple(item)) for item in state.get("team", [])
        ]
        # 按 seed 预期的整个队伍（名字），研究员那里记下，下一场战斗读到队伍后核对并清成 None；不存档
        self.expected_team: list[str] | None = None
        # 这一局读到的、只在这一局有效的数据，都不存档，join 过科学家的对话之前由 clear_run_readings 清掉：
        # 和科学家对话时右上角显示着极矿石数量的那一张截图（读极矿石时取走）；
        # 没破解时这一局读到的极矿石（None 是看了没读到）和读过了没有；这一局在选球界面看到过的球和数量
        # （game.balls 存档，会带着上一局的）
        self.ore_screen: ImageChecker | None = None
        self.run_ore: int | None = None
        self.run_ore_read = False
        self.balls_seen: dict[str, int] = {}
        # 已抓到的数量和顺序
        self.num_caught: int = state.get("num_caught", 0)
        self.caught: list[str] = state.get("caught", [])
        # 这一局每一关倒下了几次，每打完一关加一项，没倒下是 0
        self.faints: list[int] = state.get("faints", [])
        # 这一局每一关自己上场的是哪只，每打完一关（抓到时）加一项；换不换时算自己整局的分要用
        self.fielded: list[str] = state.get("fielded", [])
        # 这一局自己做过的决定，按先后：每抓到一只换没换、每个研究员换没换（upstream.Walker 按它推随机数）
        self.choices: list[bool] = state.get("choices", [])
        # 开局（大厅菜单读到 seed 时）算好的整局的选择，按先后；第 len(choices) 项就是现在要做的这一个。
        # 路上对不上时从现在起重算替换。锁定的图下一局照用，所以 start_run 不清，check_keep 清旧数据时一起清
        self.planned: list[Choice] = [
            cast(Choice, tuple(item)) for item in state.get("planned", [])
        ]
        # 这张图选首发和路线时的总分，以及其中三关的分、首领分（见 plan.py），最高都是 1。
        # 旧版本存的 route_score 是旧算法的分，那时没有 stage_score、boss_score，读出来是 0
        self.route_score: float = state.get("route_score", 0.0)
        self.stage_score: float = state.get("stage_score", 0.0)
        self.boss_score: float = state.get("boss_score", 0.0)
        # 各种球还剩几个：{球名: 数量}
        self.balls: dict[str, int] = state.get("balls", {})
        # 这一局开始的时间（time.time()），join 一开始记下
        self.started: float = state.get("started", 0.0)
        # 这一局选的是不是「不指定」：join 设，select_pokemon 看到就只打这一局
        self.unspecified: bool = state.get("unspecified", False)

    @property
    def dynite_ore(self) -> int:
        return self._dynite_ore

    @dynite_ore.setter
    def dynite_ore(self, count: int) -> None:
        """记下读到的极矿石数量，从此知道有多少个。"""
        self._dynite_ore = count
        self.ore_known = True

    @property
    def lives(self) -> int:
        """还剩几条命：开局的命数减去这一局已经打完的各关倒下的次数。"""
        return MAX_LIVES - sum(self.faints)

    @property
    def in_boss_battle(self) -> bool:
        """现在是不是第 4 场（已经抓到 3 只），对手是首领。"""
        return self.num_caught == 3

    def record_ball(self, ball: str, count: int) -> None:
        """选球界面上看到 ball 还剩 count 个：记进存档的 balls，也记进这一局看到的 balls_seen。"""
        self.balls[ball] = count
        self.balls_seen[ball] = count

    def clear_run_readings(self) -> None:
        """一局开始（join 过科学家的对话之前）调用：清掉上一局留下的、只在一局里有效的读数。"""
        self.ore_screen = None
        self.run_ore = None
        self.run_ore_read = False
        self.balls_seen = {}

    def start_run(self) -> None:
        """join 开始时调用：记下这一局的开始时间，清掉上一局打到一半的数据（崩溃后重跑也一样）。"""
        self.started = time.time()
        self.num_caught = 0
        self.caught = []
        self.faints = []
        self.fielded = []
        self.choices = []
        self.team = []
        if self.maps is not None:
            self.maps["current_index"] = 0
        self.save()

    def check_keep(self, boss: str, seed: int) -> bool:
        """读到 boss 和 seed 后调用：判断 keep path 存着的初始宝可梦和路线能不能用。

        锁定了这张图并且 boss、seed 都对得上才沿用，返回 True；有一个对不上（崩溃、手动重启、
        换了 boss 等意外情况）就清掉 keep path 的数据，换了 boss 还要清掉胜负记录，返回 False。
        """
        if self.lock_path and boss == self.boss and seed == self.seed:
            return True
        self.switch_boss(boss)
        self.seed = seed
        self.lock_path = False
        self.path_results = []
        self.rental_pool = []
        self.candidates = []
        self.lock_pokemon_index = None
        self.maps = None
        self.planned = []
        self.route_score = 0.0
        self.stage_score = 0.0
        self.boss_score = 0.0
        self.save()
        return False

    def switch_boss(self, boss: str) -> None:
        """要刷的首领是 boss：和上一只不一样就清掉上一只的记录（胜负、抓到的数量、闪光）。不存档。"""
        if boss != self.boss:
            self.lock_results = []
            self.caught_total = 0
            self.shinies = []
        self.boss = boss

    def finish_run(self, shinies: list[int]) -> tuple[bool, str]:
        """select_pokemon 结束时调用：记下这一局的胜负、抓到的数量和闪光，算锁定还是解锁，
        返回 (锁定, 写进战报的锁定情况)。shinies 是闪光的那几只在这一局抓到的顺序里的序号。

        带走了闪光不锁定。选的是「不指定」只打这一局，也不锁定（不重启游戏）。配置 keep_path 没开时也不锁定（keep path 要重启游戏，
        下次和科学家说话要付极矿石）。极矿石不多于 lock_min_ore 个时也不锁定，已经锁定的解锁；没读到过极矿石（ore_known 是 False）不知道有多少，不算少。
        锁定的图：只看锁定以来的胜负，见 _should_unlock；赢了的局不管用了多久、倒下几次都保持。
        没锁定的图：打赢、倒下次数和用时都在范围内，就锁定这张图。
        """
        config = self._config
        won = self.num_caught == 4
        faints = MAX_LIVES - self.lives
        minutes: float = (time.time() - self.started) / 60
        self.lock_results.append(won)
        self.caught_total += self.num_caught
        for index in shinies:
            self.shinies.append(
                Shiny(
                    time=time.strftime("%Y-%m-%d %H:%M:%S"),
                    round=len(self.lock_results),
                    stage=index + 1,
                    pokemon=self.caught[index],
                )
            )
        if shinies:
            self.lock_path = False
            lock = "带走了闪光，不锁定"
        elif self.unspecified:
            self.lock_path = False
            lock = "选的是不指定，只打这一局，不锁定"
        elif not self._keep_path:
            self.lock_path = False
            lock = "没有开启 keep_path，不锁定"
        elif self.ore_known and self.dynite_ore <= config.lock_min_ore:
            self.lock_path = False
            lock = f"极矿石只剩 {self.dynite_ore} 个，不锁定"
        elif self.lock_path:
            self.path_results.append(won)
            self.lock_path = not self._should_unlock()
            rate = self.path_results.count(True) / len(self.path_results) * 100
            lock = (
                f"这张图锁定后打了 {len(self.path_results)} 局，胜率 {rate:.0f}%，"
                f"{'继续锁定' if self.lock_path else '解锁'}"
            )
        else:
            self.lock_path = (
                won and faints <= config.lock_max_faints and minutes <= config.lock_max_minutes
            )
            # 锁定的这一局是按打赢锁的，算这张图的第 1 局
            self.path_results = [True] if self.lock_path else []
            lock = "锁定这张图" if self.lock_path else "不锁定"
        self.save()
        logging.info(f"倒下 {faints} 次，用时 {minutes:.1f} 分钟，{lock}")
        return self.lock_path, lock

    def save(self) -> None:
        """把整个状态写进 YAML；先写临时文件再替换。"""
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        temp = self.state_file.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8") as file:
            file.write("# 一局冒险的运行状态，机器写入\n")
            self._yaml.dump(self._to_dict(), file)
        os.replace(temp, self.state_file)

    def _should_unlock(self) -> bool:
        """这张锁定的图是不是该扔了。

        打满 lock_window_rounds 局之前只看输的局数，输 lock_early_fails 局就扔；
        打满之后看锁定以来的总胜率，低于 lock_min_win_rate 就扔。
        """
        results = self.path_results
        if len(results) < self._config.lock_window_rounds:
            return results.count(False) >= self._config.lock_early_fails
        return results.count(True) / len(results) < self._config.lock_min_win_rate

    def _load(self) -> GameStateSnapshot | None:
        """读 YAML 快照并返回；文件不存在时返回 None。"""
        if not self.state_file.exists():
            return None
        with self.state_file.open(encoding="utf-8") as file:
            state = self._yaml.load(file)
        return state if state else None

    def _to_dict(self) -> GameStateSnapshot:
        """当前状态的结构化快照。"""
        return GameStateSnapshot(
            boss=self.boss,
            lock_path=self.lock_path,
            seed=self.seed,
            rental_pool=self.rental_pool,
            candidates=self.candidates,
            maps=self.maps,
            lock_pokemon_index=self.lock_pokemon_index,
            lock_results=self.lock_results,
            path_results=self.path_results,
            caught_total=self.caught_total,
            shinies=self.shinies,
            dynite_ore=self.dynite_ore,
            ore_known=self.ore_known,
            team=self.team,
            num_caught=self.num_caught,
            caught=self.caught,
            faints=self.faints,
            fielded=self.fielded,
            choices=self.choices,
            planned=self.planned,
            route_score=self.route_score,
            stage_score=self.stage_score,
            boss_score=self.boss_score,
            balls=self.balls,
            started=self.started,
            unspecified=self.unspecified,
        )
