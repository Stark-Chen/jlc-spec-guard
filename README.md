# 先问再画：硬件许愿防暴雷与契约核验

#嘉立创EDA AI生态热身赛

**参赛赛道**　AI Agent（Agent Skill）

面向用 AI 设计电路的创客和硬件开发者。在动笔前问清供电、器件极性、引脚与装配等会改变设计的决策，并将确认项写进 `hardware-spec.json`。拿到嘉立创 EDA 工程后，读回原理图和 PCB 的连接，逐条核验设计是否兑现了这些要求。

Skill 按项目的功能块查阅硬件设计资料，再追问会改变设计的决定。首批指南覆盖电源与负载、USB Type-C 与充电、MCU 与传感器、机械与制造。连接核验器既可运行 JSON 案例，也可用嘉立创 EDA CLI 分别读取原理图和 PCB 网表。[硬件设计决策](skills/jlc-spec-guard/references/hardware-decisions.md) · [目标验收表](docs/acceptance.md)

## 安装和运行

需要 Git 和 Python 3.10 或更新版本。样例只使用标准库。

```sh
git clone https://github.com/Stark-Chen/jlc-spec-guard.git
cd jlc-spec-guard
python -B -m unittest discover -s tests -v
```

在 Codex 中试用需求澄清流程时，将 `skills/jlc-spec-guard/` 整个目录复制到目标项目的 `.agents/skills/`，重新打开会话后输入 `$jlc-spec-guard`，接着描述要做的板子或要修改的工程。

## 可运行的核验案例

在仓库根目录运行以下命令。示例使用构造的 JSON 读数，核验器逐条给出实际端点、网络和结论。

| 案例 | 运行命令 | 预期结果 |
| --- | --- | --- |
| 正确连接 | `python skills/jlc-spec-guard/scripts/verify.py examples/stc8h/hardware-spec.json examples/stc8h/pass.json` | 两条通过，退出码 0 |
| 原理图接反，PCB 与原理图一致 | `python skills/jlc-spec-guard/scripts/verify.py examples/stc8h/hardware-spec.json examples/stc8h/reversed.json` | 两条报告 `contract_mismatch`，退出码 1 |
| 原理图已修正，PCB 留着旧连接 | `python skills/jlc-spec-guard/scripts/verify.py examples/stc8h/hardware-spec.json examples/stc8h/stale-pcb.json` | 两条报告 `pcb_mismatch`，退出码 1 |
| Type-C 两个 CC 端点与 PCB 焊盘编号不同，且其中一条连错 | `python skills/jlc-spec-guard/scripts/verify.py examples/typec-light/hardware-spec.json examples/typec-light/stale-pcb.json` | CC1 通过，CC2 报告 `pcb_mismatch`，退出码 1 |
| Type-C 两条 CC 都连到各自终接，但在 PCB 网表中被并在一起 | `python skills/jlc-spec-guard/scripts/verify.py examples/typec-light/hardware-spec.json examples/typec-light/joined-cc.json` | 两条端点连通检查通过，CC 分离检查报告 `pcb_mismatch`，退出码 1 |

缺少某个引脚的读数时，核验器报告 `insufficient_evidence` 并返回 1。输入文件格式或 CLI 调用错误时返回 2。实际项目按已确认的器件资料和 CLI 读数建立契约。连接检查以外的验收方法可随契约记录，例如样机的供电切换行为。[设计契约](skills/jlc-spec-guard/references/design-contract.md)

## 嘉立创 EDA 接入

安装嘉立创 EDA 专业版桌面客户端并打开要核验的工程。运行 `lceda-pro doctor` 检查桥接，再从 `lceda-pro session list` 取得工程会话 ID。以下示例的 `project-session-id` 替换成实际值。

```sh
python skills/jlc-spec-guard/scripts/verify.py hardware-spec.json --session project-session-id --evidence-out eda-evidence.json
```

多板工程加 `--board` 和板名。证据文件使用新路径，以保留此前的输出。脚本会在指定会话里切换至原理图及 PCB 并分别读取网表。报告包含工程、板子、文档 ID 和客户端版本。已在 4.1.126 的两电阻测试工程及旧版温控器工程副本上实测取数。报告的通过范围是所列网络约束。布线完成情况、充电行为和温升等项目使用各自的工程或台架证据。[官方 CLI 文档](https://prodocs.lceda.cn/cn/api/guide/cli.html)

## 参考

- 14 项 AI 编程技能在需求澄清、验收和项目维护中的用法。[借鉴的工作方法](docs/workflow-practices.md)
- 赛事的开源交付、功能演示与模型兼容要求。[比赛官网](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)
- 需求追问、规格与验证工作流。[Matt Pocock 的 Skills](https://github.com/mattpocock/skills)
- 从实际工程读取网表、核对原理图与 PCB、将踩坑沉淀为规则。[KiCad PCB Workflow](https://github.com/hminhphi/kicad-pcb-workflow)
