#!/usr/bin/env python3
"""Portable exam review helper. Python 3.9+. Use -h or consult references/数据与命令.md."""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
ACTIONS = ("示范", "提示", "尝试", "独对", "独错", "订正", "复查", "存疑", "释疑", "调级", "停点")
ORIGINALS = ("原题", "补充", "变式", "预测", "排除")


def require(test, msg):
    if not test:
        raise ValueError(msg)


def child(root, name):
    path = root / name
    require(not Path(name).is_absolute() and path.resolve().is_relative_to(root.resolve()),
            "路径越出目录 " + str(name))
    require(not path.is_symlink(), "请使用真实文件 " + str(path))
    return path


def put(path, data):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def read(path):
    return path.read_text(encoding="utf-8-sig")


def signature(text):
    return hashlib.sha256(text.encode()).hexdigest()


def serial(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def clean(name):
    require(name and name.strip() == name and not re.search(r'''[\n\r#^|"/\\:'\[\]]''', name)
            and not name.startswith("."), "名称含不适合文件或双链的字符")
    return name


def init(root, name):
    clean(name)
    folder = child(root, name)
    require(not folder.exists(), "已存在同名课程，未覆盖")
    folder.mkdir(parents=True)
    for p in sorted((ASSETS / "course").iterdir()):
        if p.suffix not in (".md", ".base"):
            continue
        dest = p.name if p.name.startswith("00 ") else name + p.name
        put(folder / dest, read(p).replace("{{COURSE}}", name))
    for d in ("辅助理解", "习题库", "附件", "学习记录"):
        (folder / d).mkdir()
    cfg = dict(name=name, scope="待确认", stage="资料确认", resume="阅读课程依据，完成集中确认。", topics=[], questions=[])
    put(folder / "学习记录/课程.json", json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
    put(folder / "学习记录/作答.jsonl", "")
    publish(folder, name, summarize(cfg, {}, {}, [])[0])
    print("已创建", folder, "。由期末复习总主控维护总入口。")


def publish(folder, name, body, write=True):
    path = child(folder, "学习记录/" + name + "进度.md")
    if path.exists():
        first, _, rest = read(path).partition("\n")
        require(first == "<!-- generated " + signature(rest) + " -->", "进度页已被手动改动，已停止覆盖。请先合并批注。")
    if write:
        put(path, "<!-- generated " + signature(body) + " -->\n" + body)


def get_course(folder):
    cfg = json.loads(read(child(folder, "学习记录/课程.json")))
    clean(cfg["name"])
    require(cfg["scope"] in ("待确认", "已确认", "试跑"), "scope 只能为待确认、已确认或试跑")
    require(cfg["stage"] and cfg["resume"], "缺少阶段或接续说明")
    return cfg


def personal(folder, cfg):
    saved = {}
    for t in cfg["topics"]:
        body = read(child(folder, t["file"]))
        parts = re.split(r"(?m)^## 我的手写批注[ ]*$", body)
        require(len(parts) == 2, "找不到唯一的本人批注区域 " + t["id"])
        if parts[1].strip():
            saved[t["id"]] = parts[1]
    return signature(serial(saved))


PREP_STATES = ("基础稿", "精备中", "待补", "已精备", "未标记")


def topic_field(meta, field, default):
    mark = re.search(r"(?m)^" + re.escape(field) + r":[ \t]*([^\n]+)", meta)
    return mark[1].strip().strip("'\"") if mark else default


def audit(folder, cfg, preview=None):
    docs = {}
    aliases = {}
    for file in folder.rglob("*"):
        rel = file.relative_to(folder)
        if any(x.startswith(".") for x in rel.parts) or not file.is_file():
            continue
        if file.suffix.lower() not in (".md", ".base", ".png", ".jpeg", ".jpg", ".svg", ".webp", ".pdf", ".mp3", ".m4a"):
            continue
        child(folder, rel)
        aliases.setdefault(file.name, []).append(file)
        if file.suffix == ".md":
            docs[file] = read(file)
    if preview is not None:
        path = folder / "学习记录" / (cfg["name"] + "进度.md")
        docs[path] = preview
        if path not in aliases.get(path.name, []):
            aliases.setdefault(path.name, []).append(path)
    def get(path):
        file = child(folder, path)
        require(file in docs, "缺少笔记或题库 " + path)
        return docs[file]
    headings = {p: re.findall(r"(?m)^#{1,6} +(.+?) *$", body) for p, body in docs.items()}
    links = 0
    for file, text in docs.items():
        for target, heading in re.findall(r"\[\[([^\]#|\n]*)(?:#([^\]|\n]+))?(?:\|[^\]\n]+)?\]\]", text.replace(r"\|","|")):
            links += 1
            if target:
                lookup = target if Path(target).suffix.lower() in (".md", ".pdf", ".base", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".mp3", ".m4a") else target + ".md"
                options = [p for p in aliases.get(Path(lookup).name, [])
                           if p.relative_to(folder).as_posix() == lookup or p.as_posix().endswith("/"+lookup)]
                require(len(options) == 1 and (options[0] in docs and bool(docs[options[0]]) or options[0].is_file() and options[0].stat().st_size), f"{file.name} 链接缺失、空白或重名 {target}")
                dest = options[0]
            else:
                dest = file
            if heading and dest in docs:
                require(heading in headings[dest], f"{file.name} 标题不存在 {dest.name}#{heading}")
    topics, questions = {}, {}
    for t in cfg["topics"]:
        k = t["id"]
        require(k and k not in topics and t["source"].strip(), "考点重复、缺来源或无编号 " + k)
        body = get(t["file"])
        require(body.count("## 我的手写批注") == 1, "缺手写区域或重复 " + k)
        for section in ("核心知识", "考试要求"):
            match = re.search(r"(?ms)^## "+section+r" *\n(.*?)(?=^## |\Z)", body)
            require(match and match[1].strip(), f"{k} 缺少{section}")
        meta = body.split("\n---",1)[0] if body.startswith("---\n") else ""
        rounds = [topic_field(meta, name, "待核") for name in ("一轮", "二轮")]
        prep = topic_field(meta, "备课", "未标记")
        require(prep in PREP_STATES, f"{k} 备课状态无效 {prep}")
        chapter = topic_field(meta, "章节", Path(t["file"]).parent.name or "未分章")
        require(chapter and "|" not in chapter, f"{k} 章节无效")
        topics[k] = dict(t, rounds=rounds, prep=prep, chapter=chapter)
    for q in cfg["questions"]:
        k = q["id"]
        require(k and re.fullmatch(r"[\w.-]+", k) and k not in questions, "重复或无效题号 " + k)
        require(q["kind"] in ORIGINALS and q["topic"] in topics and q["source"].strip(), "题型、来源或考点无效 " + k)
        require(q["round"] in (1, 2) and isinstance(q["parts"], int) and q["parts"] > 0, "轮次或小问数无效 " + k)
        if q["kind"] == "排除":
            require(q.get("reason"), "未说明排除依据 " + k)
        text = get(q["file"])
        chunks = re.findall(r"(?ms)^## "+re.escape(k)+r" *\n(.*?)(?=^## |\Z)", text)
        require(len(chunks) == 1, "题面缺失或题号重复 " + k)
        stem, _, solution = chunks[0].partition("> [!success]-")
        require(solution.strip().count("\n") >= 1 and len(stem.strip()) > 15, "缺题面或折叠答案 " + k)
        if q["parts"] > 1:
            numbers = re.findall(r"(?m)^（(\d+)）", stem)
            require(numbers == [str(j+1) for j in range(q["parts"])], "小问缺失、重复或顺序有误 " + k)
        questions[k] = q
    bank_files = {q["file"] for q in questions.values()}
    for file, body in docs.items():
        if file.relative_to(folder).parts[0] == "习题库" or file.relative_to(folder).as_posix() in bank_files:
            for k in re.findall(r"(?m)^## +(\S+) *$", body):
                require(k in questions and questions[k]["file"] == file.relative_to(folder).as_posix(),
                        "发现未登记题目 " + k)
        if re.search(r"(?m)^类别: *考点 *$",body):
            require(any(t["file"]==file.relative_to(folder).as_posix() for t in topics.values()),
                    "已写考点未登记 " + file.name)
    for file in (cfg["name"]+"一轮.md",cfg["name"]+"二轮.md"):
        plan = get(file)
        for k,t in topics.items():
            if t["prep"] != "未标记" or t.get("prepared", True):
                require("[[" + Path(t["file"]).stem + "#" in plan or
                        "[[" + Path(t["file"]).stem + "]]" in plan or
                        "[[" + Path(t["file"]).stem + "|" in plan, file+" 缺少考点 "+k)
    return topics, questions, links


def new_event(arg):
    event = dict(id=arg.id, q=arg.q, what=arg.what, by=arg.by, level=arg.level,
                cause=arg.cause, next=arg.next, round=arg.round, date=arg.date)
    if arg.chapter:
        event["chapter"] = arg.chapter
    return event


def verify_event(e, questions):
    require(e["id"] and e["what"] in ACTIONS and e["round"] in (1, 2), "事件编号、动作或轮次错误")
    dt.date.fromisoformat(e["date"])
    require(e["next"].strip() and "\n" not in e["next"], "请记录下一步")
    if e["what"] == "停点":
        require(not e["q"], "单独的停点不绑定题目")
        return
    require(e["q"] in questions and e["level"] in (0, 1, 2, 3), "题号或错误级别无效")
    require(e["by"] in ("自核", "批改", "教学"), "核对方式有误")
    if e["what"] in ("独错", "独对", "复查", "订正"):
        require(e["by"] in ("自核", "批改"), "记录完整作答或订正时必须标自核或批改")
    if e["what"] in ("独错","调级"):
        require(e["level"] > 0, "独错或调级需要错误等级")
    if e["level"]:
        require(e["what"] in ("独错", "提示", "尝试", "调级") and e["cause"].strip(), "有等级时请标出原因和相应动作")
    if e["what"] in ("存疑", "释疑"):
        require(e["cause"].strip(), "写明冲突或裁决依据")


def summarize(cfg, ts, qs, events):
    states = {k:dict(first=None, attempted=False, issue=False, ever=False, level=0,
                     cause="", last="未做", first_by="", reviewed=False, basis="", need2=False) for k in qs}
    for k,q in qs.items():
        if q.get("pending"):
            states[k].update(issue=True, basis=q["pending"])
    chapters = {}
    for topic in ts.values():
        counts = chapters.setdefault(topic["chapter"], dict.fromkeys(PREP_STATES, 0))
        counts[topic["prep"]] += 1
    stops = {}
    resume = cfg["resume"]
    seen = set()
    for e in events:
        verify_event(e, qs)
        require(e["id"] not in seen, "重复的事件编号 " + e["id"])
        seen.add(e["id"])
        resume = e["next"]
        owner = ts[qs[e["q"]]["topic"]]["chapter"] if e["q"] else None
        chapter = e.get("chapter", owner)
        if chapter is not None:
            require(chapter in chapters, f"未登记章节 {chapter}")
            require(not owner or owner == chapter, f"题号 {e['q']} 属于{owner}，无法在{chapter}登记")
            stops[chapter] = resume
        w = e["what"]
        if w == "停点":
            continue
        s = states[e["q"]]
        if w in ("存疑", "释疑"):
            s["issue"] = w == "存疑"
            s["basis"] = e["cause"]
            continue
        if w == "调级":
            require(s["level"] and not s["issue"], "仅可调整已登记且无争议的未关闭错项")
            s.update(level=e["level"], cause=e["cause"], need2=e["level"] == 1)
            continue
        s["last"] = w
        if w in ("尝试", "独对", "独错"):
            s["attempted"] = True
        if w in ("独对", "独错") and s["first"] is None:
            s["first"] = w == "独对"
            s["first_by"] = e["by"]
        if e["level"]:
            s["ever"] = True
            if not s["level"] or e["level"] <= s["level"]:
                s["level"], s["cause"] = e["level"], e["cause"]
            if e["level"] == 1:
                s["need2"] = True
        level = s["level"]
        if (w == "独对" and (not s["need2"] or e["round"] == 2)) or (level in (2,3) and w == "复查") or (level == 3 and w == "订正"):
            s["level"], s["need2"] = 0, False
    keys = [k for k,q in qs.items() if q["kind"] == "原题"]
    reliable = [states[k] for k in keys if not states[k]["issue"]]
    n = len(keys)
    done = sum(s["first"] is not None for s in reliable)
    good = sum(s["first"] is True for s in reliable)
    touched = sum(states[k]["attempted"] for k in keys)
    errors = [s for s in reliable if s["ever"]]
    closed = sum(s["level"] == 0 for s in errors)
    outstanding = [k for k in keys if states[k]["level"] or states[k]["issue"]]
    def ratio(a,b):
        return f"{a}/{b}（{100*a/b:.1f}%）" if b else "待测"
    def link(k):
        return "[[" + Path(qs[k]["file"]).stem + "#" + k + "|" + k + "]]"
    lines = [f"# {cfg['name']} · 进度", "", "## 继续学习", "", resume, "",
             f"范围 {cfg['scope']} · 阶段 {cfg['stage']} · 登记考点 {len(ts)} 个", "",
             "## 原题进度", "", "| 指标 | 当前 |", "|---|---|",
             "| 亲自尝试 | "+ratio(touched,n)+" |", "| 独立完整覆盖 | "+ratio(done,n)+" |",
             "| 首次独做正确 | "+ratio(good,done)+" |", "| 错题关闭 | "+ratio(closed,len(errors))+" |", "",
             "待核题保留在原题分母，核清前暂停计入独做和正确统计。示范和提示不能替代独做。", ""]
    prepared = sum(row["已精备"] for row in chapters.values())
    lines.extend(["## 备课状态", "", f"已精备 {prepared}/{len(ts)} 个考点。以下仅衡量讲义准备情况，学习与作答另计。", ""])
    if chapters:
        fields = [f for f in PREP_STATES if f != "未标记" or any(row[f] for row in chapters.values())]
        lines.extend(["| 章节 | " + " | ".join(fields) + " |", "|---|" + "---:|" * len(fields)])
        for ch, row in chapters.items():
            lines.append("| " + ch + " | " + " | ".join(str(row[f]) for f in fields) + " |")
        lines.append("")
    lines.extend(["## 章节停点", ""])
    lines.extend([f"- **{ch}**　{stops[ch]}" for ch in chapters if ch in stops] or
                 ["尚无分章记录。旧停点请核对「继续学习」和本章导航，勿跨章续接。"])
    lines.append("")
    lines.extend(["## 两轮考点覆盖", "", "按登记考点的实际完成标记统计，原题分配比例只用于安排练习。", ""])
    for i, name in enumerate(("一轮", "二轮")):
        count = sum(t["rounds"][i] == "已完成" for t in ts.values())
        lines.append(f"- {name}完成 {ratio(count,len(ts))}")
    lines.extend(["","## 原题分配",""])
    for r in (1,2):
        chosen = [k for k in keys if qs[k]["round"] == r]
        todo = [k for k in chosen if states[k]["first"] is None or states[k]["issue"]]
        lines.extend([f"**第{r}轮原题**　已独做 {len(chosen)-len(todo)}/{len(chosen)}　"+(" · ".join(map(link,todo)) or "无待做题"),""])
    lines.extend(["## 课末巩固", ""])
    pending = [k for k,q in qs.items() if q["kind"]!="排除" and states[k]["level"]==2 and not states[k]["issue"]]
    for k in pending:
        lines.append("- "+link(k)+" · [["+Path(ts[qs[k]["topic"]]["file"]).stem+"]] · "+states[k]["cause"])
    if not pending:
        lines.append("暂无二级待查项，无需额外加题。")
    lines.extend(["","## 待巩固与待核", ""])
    for k in outstanding:
        s = states[k]
        cause = "向老师核实 · "+s["basis"] if s["issue"] else ("","一级重做","二级复查","三级订正")[s["level"]]+" · "+s["cause"]
        lines.append("- "+link(k)+" · [["+Path(ts[qs[k]["topic"]]["file"]).stem+"]] · "+cause)
    for k, q in qs.items():
        if q["kind"] in ("原题", "排除"):
            continue
        s = states[k]
        if s["issue"] or s["level"] in (1,3):
            cause = "资料待核 · "+s["basis"] if s["issue"] else ("一级重做" if s["level"]==1 else "三级订正")+" · "+s["cause"]
            lines.append("- "+link(k)+" · 补充练习 · "+cause)
    if not outstanding:
        lines.append("暂无已登记的原题错项。")
    lines.extend(["","## 作答明细","","| 原题 | 首次独做 | 核对 | 最近动作 |","|---|---|---|---|"])
    for k in keys:
        s = states[k]
        first = "待核" if s["issue"] else {None:"未完成",True:"对",False:"错"}[s["first"]]
        label = link(k).replace("|", r"\|")
        lines.append(f"| {label} | {first} | {s['first_by'] or '—'} | {s['last']} |")
    lines.extend(["",f"其他题目共 {len(qs)-n} 道，单独记录，不计入原题覆盖。",""])
    for k in qs:
        if k not in keys:
            lines.append(f"- {link(k)} · {qs[k]['kind']} · {states[k]['last']}")
    return "\n".join(lines)+"\n", (n>0 and done == n and not outstanding and bool(ts) and cfg["scope"]=="已确认")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    cmd = p.add_subparsers(dest="command", required=True)
    for name in ("init", "check", "record", "fingerprint"):
        a = cmd.add_parser(name)
        a.add_argument("folder", type=Path)
        if name == "init":
            a.add_argument("name")
        if name == "check":
            a.add_argument("--publish",action="store_true")
            a.add_argument("--finish",action="store_true")
            a.add_argument("--guard",default="")
        if name == "record":
            a.add_argument("id")
            a.add_argument("what", choices=ACTIONS)
            a.add_argument("--q",default="")
            a.add_argument("--chapter", default="", help="本章名称，应与考点属性中的章节一致")
            a.add_argument("--by",default="教学")
            a.add_argument("--round",type=int,choices=[1,2],required=True)
            a.add_argument("--level",type=int,default=0)
            a.add_argument("--cause",default="")
            a.add_argument("--next",required=True)
            a.add_argument("--date",default=dt.date.today().isoformat())
    arg = p.parse_args()
    folder = arg.folder.resolve()
    if arg.command == "init":
        return init(folder, arg.name)
    cfg = get_course(folder)
    if arg.command == "fingerprint":
        print(personal(folder, cfg))
        return
    if arg.command == "check" and arg.guard:
        require(arg.guard == personal(folder, cfg), "本人手写批注发生变化，请核对原文后再发布")
    # Verify the new generated page before replacing the old one, including after renaming a topic.
    publishing = arg.command == "record" or arg.publish
    placeholder = "## 备课状态\n## 章节停点\n## 继续学习\n## 原题进度\n## 待巩固与待核\n## 作答明细\n## 课末巩固\n## 两轮考点覆盖\n## 原题分配\n" if publishing else None
    ts, qs, links = audit(folder, cfg, placeholder)
    log = child(folder, "学习记录/作答.jsonl")
    raw = read(log)
    events = [json.loads(line) for line in raw.splitlines() if line.strip()]
    publish(folder, cfg["name"], "", False)
    if arg.command == "record":
        event = new_event(arg)
        verify_event(event, qs)
        old = [e for e in events if e["id"] == event["id"]]
        if old:
            require(old == [event], "同一事件编号已有不同记录")
            print("已登记过，未重复写入")
        else:
            events.append(event)
    report, eligible = summarize(cfg, ts, qs, events)
    if publishing:
        audit(folder, cfg, report)
        if arg.command == "record" and not old:
            require(read(log) == raw, "记录已变化，请重读后合并")
            put(log, raw.rstrip("\n") + ("\n" if raw.strip() else "") + serial(event) + "\n")
        publish(folder, cfg["name"], report)
        _, _, links = audit(folder, cfg)
    print(f"结构检查通过 · {len(ts)} 个考点 · {len(qs)} 道登记题 · 检查双链 {links} 处")
    print(report)
    if arg.command == "check" and arg.finish:
        require(eligible, "暂不能结清原题。请检查范围确认、独做缺口、待重做和争议。")
        print("登记范围内的原题可结清。考纲完整性和实际掌握须另核。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError) as e:
        sys.exit("检查未通过 · "+str(e))
