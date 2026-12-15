# 先问再画：硬件许愿防暴雷与契约核验

#嘉立创EDA AI生态热身赛

**参赛赛道**　AI Agent（Agent Skill）

面向用 AI 设计电路的创客和硬件开发者。在动笔前问清供电、器件极性、引脚与装配等会改变设计的决策，并将确认项写进 `hardware-spec.json`。拿到嘉立创 EDA 工程后，读回原理图和 PCB 的连接，逐条核验设计是否兑现了这些要求。

目前仓库包含 Skill 工作流和引脚网络核验器。下方三个案例使用构造的 JSON 数据，覆盖正确连接、原理图接反和 PCB 未同步。真实 `.eprj3` 数据读取、模型复现和演示视频的进度见[目标验收表](docs/acceptance.md)。

## 安装和运行

需要 Git 和 Python 3.10 或更新版本。样例只使用标准库。

```sh
git clone https://github.com/Stark-Chen/jlc-spec-guard.git
cd jlc-spec-guard
python -B -m unittest discover -s tests -v
```

在 Codex 中试用需求澄清流程时，将 `skills/jlc-spec-guard/` 整个目录复制到目标项目的 `.agents/skills/`，重新打开会话后输入 `$jlc-spec-guard`，接着描述要做的板子或要修改的工程。

## 三个核验案例

在仓库根目录运行以下命令。核验器输出 JSON，逐条给出期望网络、原理图读数、PCB 读数及结论。

| 案例 | 运行命令 | 预期结果 |
| --- | --- | --- |
| 正确连接 | `python skills/jlc-spec-guard/scripts/verify.py examples/stc8h/hardware-spec.json examples/stc8h/pass.json` | 两条通过，退出码 0 |
| 原理图接反，PCB 与原理图一致 | `python skills/jlc-spec-guard/scripts/verify.py examples/stc8h/hardware-spec.json examples/stc8h/reversed.json` | 两条报告 `contract_mismatch`，退出码 1 |
| 原理图已修正，PCB 留着旧连接 | `python skills/jlc-spec-guard/scripts/verify.py examples/stc8h/hardware-spec.json examples/stc8h/stale-pcb.json` | 两条报告 `pcb_mismatch`，退出码 1 |

缺少某个引脚的读数时，核验器报告 `insufficient_evidence` 并返回 1。输入文件格式错误时返回 2。样例的位号和网络名用于说明输入格式，实际工程以已确认的器件资料和 CLI 读数为准。

## 嘉立创 EDA 接入

计划用嘉立创 EDA 专业版桌面客户端的 `lceda-pro` 读取同一工程版本的原理图网表和 PCB 焊盘网络，转换为核验器输入。真实工程复现将记录客户端版本、运行命令、关键读数和预期结果。可以通过 `lceda-pro doctor` 检查本机的桌面桥接连接。[官方 CLI 文档](https://prodocs.lceda.cn/cn/api/guide/cli.html)

## 参考

- 赛事的开源交付、功能演示与模型兼容要求。[比赛官网](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)
- 需求追问、规格与验证工作流。[Matt Pocock 的 Skills](https://github.com/mattpocock/skills)
- 从实际工程读取网表、核对原理图与 PCB、将踩坑沉淀为规则。[KiCad PCB Workflow](https://github.com/hminhphi/kicad-pcb-workflow)
