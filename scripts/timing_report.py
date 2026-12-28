"""统计按键之后多久出画面，用来定画面类的 interval。

用法：uv run python scripts/timing_report.py runs/<脚本名>/<名字>，读每台机器 timing/ 下的全部文件。
每一行是一个流程里按同一个键、等同样几个画面、等到同一个画面的：每台机器几次、平均、最慢几秒出现、补按过几次。
时间从第一次按完算到画面第一次出现；补按过的不算进平均和最慢，单独列。最后一列是两台里最慢的。
"""

import re
import sys
from collections import defaultdict
from pathlib import Path
from statistics import fmean

ACTION = re.compile(r"按完 (\w+)，|推完摇杆 (\w+)")
WAIT = re.compile(r"\| (\w+) \| 等 (.+?) \| 等到 (\w+) \| 出现 ([\d.-]+).*\| 按了 (\d+) 次：(.*)")
TIMEOUT = re.compile(r"\| (\w+) \| 等 (.+?) \| 没等到")


def main(run: Path) -> None:
    # (流程, 按的键, 等的画面, 等到的画面) → 机器名 → 只按了一次的出现时间
    seen: dict[tuple[str, str, str, str], dict[str, list[float]]] = defaultdict(
        lambda: defaultdict(list)
    )
    # 同上 → 补按过的：机器名、每次按的时间、出现的时间
    again: dict[tuple[str, str, str, str], list[str]] = defaultdict(list)
    for path in sorted(run.glob("*/timing/*.log")):
        machine, button = path.parts[-3], ""
        for line in path.read_text(encoding="utf-8").splitlines():
            if action := ACTION.search(line):
                button = action[1] or f"摇杆{action[2]}"
            elif wait := WAIT.search(line):
                key = (wait[1], button, wait[2], wait[3])
                if wait[5] == "1":
                    seen[key][machine].append(float(wait[4]))
                else:
                    again[key].append(f"{machine} 按 {wait[6]} 出现 {wait[4]}")
            elif timeout := TIMEOUT.search(line):
                print(f"没等到：{machine} {timeout[1]} 等 {timeout[2]}（{path.name}）")
    for key in sorted(seen.keys() | again.keys()):
        flow, button, waited, reached = key
        machines = [
            f"{machine} {len(times)} 次 平均 {fmean(times):.2f} 最慢 {max(times):.2f}"
            for machine, times in sorted(seen[key].items())
        ]
        slowest = max((max(times) for times in seen[key].values()), default=None)
        print(f"{flow} | 按 {button} | 等 {waited} | 到 {reached}")
        print(f"    {'；'.join(machines) or '没有只按一次的'} | 最慢 {slowest}")
        if again[key]:
            print(f"    补按 {len(again[key])} 次：{'；'.join(again[key][:5])}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
