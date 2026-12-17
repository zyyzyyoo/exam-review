"""Generate a fictional exam-review vault in a new directory. Python 3.9+."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "skills/exam-review/scripts/review.py"
COURSE = "数据小课"
TOPICS = [
    ("第1章", "均值", "把总量平均分给每个观测值，均值等于总和除以个数。",
     "3、5、10 合计 18，共 3 项，所以均值为 6。若每项都增加 2，均值也增加 2。"),
    ("第2章", "中位数", "先排序。奇数个数取中间一项，偶数个数取中间两项的均值。",
     "把 9、2、6、4 排成 2、4、6、9。中间是 4 和 6，所以中位数是 5。"),
]
# Each question is original to this example. No student data or answer history.
QUESTIONS = [
    ("Q1", 1, 1, "三天读了 4、8、9 页。平均每天读几页？", "分母看天数。", "合计 21 页，除以 3 天，得 7 页/天。"),
    ("Q2", 2, 1, "五次等待时间为 8、2、5、1、9 分钟。中位数是多少？", "先按从小到大排列。", "排序得到 1、2、5、8、9，第三项是 5 分钟。"),
    ("Q3", 1, 2, "四次读数的均值为 6，每次读数都减少 1。新均值是多少？", "总量减少多少？", "新总量为 24 − 4 = 20，均值为 5。"),
]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def build(root):
    # Never merge with a real vault, including an existing empty folder.
    root.mkdir(parents=True, exist_ok=False)
    subprocess.run([sys.executable, TOOL, "init", root, COURSE], check=True)
    course = root / COURSE
    index = course / "学习记录/课程.json"
    config = json.loads(index.read_text(encoding="utf-8"))
    config.update(scope="试跑", stage="一轮", resume="打开 [[示例01 均值]]，先独做 Q1。")
    write(root / "00 期末复习总览.md", "# 期末复习 · 演示\n\n[[数据小课/00 课程总览|打开数据小课]]")
    write(course / "数据小课依据.md", "# 示例范围\n\n只考均值和中位数。两章三道自编题，全部为虚构教学数据。")
    for n, (chapter, name, core, example) in enumerate(TOPICS, 1):
        title = f"示例{n:02d} {name}"
        path = f"{chapter}/{title}.md"
        config["topics"].append(dict(id=f"K{n}", file=path, source="示例范围"))
        links = []
        for qid, topic, rnd, stem, hint, answer in QUESTIONS:
            if topic != n:
                continue
            bank = f"习题库/示例题库{n}.md"
            config["questions"].append(dict(id=qid, topic=f"K{n}", kind="原题",
                parts=1, round=rnd, file=bank, source="自编试跑题"))
            with (course / bank).open("a", encoding="utf-8") as f:
                f.write(f"## {qid}\n\n第 {rnd} 轮 · [[{title}]]\n\n{stem}\n\n"
                        f"> [!hint]- 一步提示\n> {hint}\n\n"
                        f"> [!success]- 完整解答\n> {answer}\n\n")
            links.append(f"第 {rnd} 轮 [[示例题库{n}#{qid}|{qid}]]")
        write(course / path, f"""---
课程: {COURSE}
类别: 考点
章节: {chapter}
优先级: 基础
备课: 基础稿
一轮: 待学
二轮: 待学
掌握: 待测
---
# {name}

## 考试要求

能从一组数据求出{name}，并说明计算过程。

## 核心知识

{core}

## 课件与详细讲解

{example}

## 练习与掌握情况

{" · ".join(links)}

## 我的手写批注
""")
        for rnd, link in [("一轮", f"[[{title}]]"), ("二轮", f"![[{title}#核心知识]]")]:
            with (course / f"{COURSE}{rnd}.md").open("a", encoding="utf-8") as f:
                f.write(f"\n## {chapter}\n\n{link}\n")
    write(index, json.dumps(config, ensure_ascii=False, indent=2))
    subprocess.run([sys.executable, TOOL, "check", course, "--publish"], check=True,
                   stdout=subprocess.DEVNULL)
    print("示例已就绪。请打开", root / "00 期末复习总览.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="要新建的演示文件夹")
    args = parser.parse_args()
    if args.folder.exists():
        parser.error("目标已存在，请换用一个新的路径。")
    build(args.folder.resolve())
