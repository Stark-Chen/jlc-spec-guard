# 先问再画

把硬件愿望转成可交接的设计需求书。适用于从零许愿、旧板改版和需求变更。给出关键取舍、工况、可验收的条件和阻塞问题。工程设计与样机验证由下游完成。

## 全局安装与调用

将 `skills/jlc-spec-guard` 整个目录复制到 `~/.codex/skills/`，保留目录名。重新打开 Codex 会话，主动输入 `$jlc-spec-guard` 或在选择器中指定。Codex 已配置仅显式调用。脚本使用 Python 3.9+ 标准库。Windows 下可将命令中的 python 换成可用解释器的完整路径。

```text
$jlc-spec-guard 我想做个 Type-C 充电灯，边充边亮，拔线后也要亮。
```

最高亮度时，电池是否还要持续充入电量？这个决定影响输入功率预算。只看灯亮或充电指示灯，无法判断电池的净充入量。可以说“先出草案并保存”，生成项目内的 `hardware-spec.json`。

有旧板时附上已保存的 `.eprj3` 索引和同级 sch 目录。Skill 可只读提取器件、页名、位号和网络标签。旧版需求书经核对后沿用条目编号。对公开项目可检索立创开源硬件平台并核实页面证据。只做本地分析时说明“离线”。

## 需求确认后如何交接

可以在许愿时就说“等我确认整版需求后，交给嘉立创 EDA，在指定的新工程里继续做原理图，先不做 PCB”。确认后结束需求访谈。已经说清的范围无需再问。只要需求书时，到此结束。

需要交接时，[交接工具](skills/jlc-spec-guard/references/handoff.md)会把目标工程、范围与需求书版本关联。由同一会话的 AI 读取需求并通过本机 CLI 只读检查连接、匹配工程。接下来由宿主按用户授权继续。CLI 没有直接导入需求书的命令，工具本身不会改图、启动后台代理或关闭会话。

只想试跑时可说“确认本版，交给嘉立创 EDA，只读预检，不改图”，并指定已有工程路径。也可带着同目录的 `hardware-spec.json`、`hardware-spec.handoff.json` 在新会话恢复。两份文件均留在本地。

## 复现

在仓库根目录运行。前三项覆盖供电冲突、续航不足和未完成的交接。最后一项运行离线测试。

```sh
python skills/jlc-spec-guard/scripts/budget.py power 5 1 12 1
python skills/jlc-spec-guard/scripts/budget.py battery 2000 365 100 3 60 0
python skills/jlc-spec-guard/scripts/validate_spec.py examples/nightlight.json
python -m unittest discover -s tests -v
```

| 案例 | 预期结果 |
| --- | --- |
| 5 V 1 A 持续供 12 V 1 A | 理想转换仍差 7 W |
| 2000 mAh，每分钟活动 3 秒、100 mA，其余为零 | 均值 5 mA，理想约 16.7 天 |
| 充电小夜灯草案 | draft，边充边亮仍需确认。加 --require-ready 时退出码为 1 |
| 离线回归 | 25 项，含图页解析、变更传递、旧阻塞项关闭和交接检查 |

逐一在新对话中调用 `$jlc-spec-guard` 并发送案例的初始输入，再补充确认条件并要求保存。对照每个案例的验收点检查判断。

- [Type-C 充电小夜灯](examples/typec-light.md)
- [5 V 温控风扇板](examples/temperature-fan.md)
- [装进旧外壳的控制板](examples/enclosure-controller.md)
- [20 个首轮对照案例](examples/comparison.md)
- [目标验收表和真实工程复现](docs/acceptance.md)

#嘉立创EDA AI生态热身赛
