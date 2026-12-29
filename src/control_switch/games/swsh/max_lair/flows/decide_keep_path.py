"""DecideKeepPath：打完一局，决定下一局用不用 keep path。"""

import time
from typing import NamedTuple

from control_switch.flows import Flow

from ..clients import MaxLairSwitch
from ..session import MaxLairSession


class KeepPath(NamedTuple):
    """下一局用不用 keep path，和原因。"""

    keep: bool
    reason: str


class DecideKeepPath(Flow[MaxLairSession, MaxLairSwitch, KeepPath]):
    """keep path 只对房主有用，只看房主的：重启游戏抓到的就都不要了，所以房主出了闪光不用。要在 finish_round 之前跑。"""

    def run(self) -> KeepPath:
        run_file = self._sw.run_file
        if reason := self._refusal():
            return KeepPath(False, f"不用，{reason}")
        if run_file.record.keep_path:
            return self._check_results((*run_file.record.path_results, run_file.won))
        return self._check_round()

    def _refusal(self) -> str:
        """一定不能用的原因，没有是空的。"""
        run_file, config = self._sw.run_file, self._sw.config
        if any(pokemon.is_shiny for pokemon in run_file.shiny_checks.get(run_file.host, ())):
            return "房主出了闪光"
        if not run_file.chosen_boss:
            return "选的是「不指定」"
        if run_file.machine(run_file.host).ore < config.min_ore:
            return f"房主的极矿石少于 {config.min_ore} 个"
        return ""

    def _check_results(self, results: tuple[bool, ...]) -> KeepPath:
        """正在用的，看这张路线图每一局赢没赢，results 已经加上了这一局。"""
        config = self._sw.config
        rate = results.count(True) / len(results)
        if len(results) < config.keep_rounds:
            keep = results.count(False) < config.keep_max_losses
        else:
            keep = rate >= config.keep_min_win_rate
        text = f"这张路线图打了 {len(results)} 局，胜率 {rate:.0%}"
        return KeepPath(keep, f"{'接着用' if keep else '不再用'}，{text}")

    def _check_round(self) -> KeepPath:
        """还没用的，看这一局打得好不好。"""
        run_file, config = self._sw.run_file, self._sw.config
        minutes = (time.time() - run_file.round.started) / 60
        max_minutes = config.keep_max_minutes
        if len(run_file.team) > 1:
            max_minutes *= config.keep_team_time_ratio
        if not run_file.won:
            return KeepPath(False, "不用，这一局输了")
        if sum(run_file.round.faints) > config.keep_max_faints:
            return KeepPath(False, f"不用，倒下超过 {config.keep_max_faints} 次")
        if minutes > max_minutes:
            return KeepPath(False, f"不用，超过 {max_minutes:.0f} 分钟")
        return KeepPath(True, "下一局开始用")
