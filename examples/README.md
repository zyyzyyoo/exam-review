# 试跑一门数据小课

在仓库根目录运行。需要 Python 3.9 或更高版本，无需课件、插件或账号。示例只创建新文件夹，若目标已存在，请换一个路径。

```sh
python3 examples/demo.py ./demo-vault
```

用 Obsidian 打开 `demo-vault`，从「00 期末复习总览」进入「数据小课 → 一轮 → 示例01 均值」。在阅读视图中，提示和解答默认折叠。两章三题都是自编内容，初始独做数为 0。为了缩小示例，这里从考点页直接进入题库，省略了正式课的章节导航。

## 用 Codex 体验

在能访问这个文件夹的 Codex 对话里发送下面这段。若路径不同，请先替换。

```text
请用 $exam-review 担任数据小课第1章教学对话。只在 ./demo-vault 里操作。
这是一次试跑，只用示例材料。请讲解均值，再给我 Q1，等我作答。
先别给答案，保留 Q3 给第二轮。按我的实际作答保存本章停点并刷新进度。
```

## 单独验证记录工具

下面的命令只用于一份全新的试跑副本。第一条记录暂停位置，第二条以虚构的正确作答演示计数。请勿对正式课程模拟作答。

```sh
tool=skills/exam-review/scripts/review.py
course=demo-vault/数据小课
python3 "$tool" record "$course" demo-stop 停点 --chapter 第1章 --round 1 --next "先独做 Q1"
python3 "$tool" record "$course" demo-q1 独对 --chapter 第1章 --round 1 --q Q1 --by 自核 --next "回忆均值的分母"
python3 "$tool" check "$course"
```

打开「学习记录 → 数据小课进度」。独立完整覆盖为 **1/3**，一轮考点完成仍为 **0/2**。做过题和整块通过分开记录。示例的范围标为「试跑」，不能用来结清正式课程。

[回到首页](../README.md) · [查看使用手册](../docs/guide.md)
