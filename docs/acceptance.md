# 目标验收表

| 目标 | 验收方法 | 结果与限制 |
| --- | --- | --- |
| 仅显式调用 | 核对用户级安装和 agents/openai.yaml | 已核对 allow_implicit_invocation 为 false，具体触发取决于宿主 |
| 找出影响设计的歧义 | [20 个离线首轮案例](../examples/comparison.md) | 已进行一次同模型对照。仅记录可复核的差异 |
| 读取旧板约束 | 用下方双页工程和空白工程复现 | 已读取 25 个带位号器件。空白工程报告证据不足 |
| 判断预算边界 | 执行 README 中的命令及回归测试 | 覆盖功率、续航、独占资源和记录空间 |
| 项目参考 | 运行下方在线命令，核对正文与当前需求的差异 | 已从公开列表发现项目并读取两页详情。站内动态搜索受访问条件影响 |
| 交付需求与局部变更 | 对样例运行 validate_spec.py，使用 --previous 比较新旧文件 | 自动检查字段、意图映射、阻塞状态及声明的依赖。工程含义需逐项复核 |

## 交接验收

按[交接流程](../skills/jlc-spec-guard/references/handoff.md)对已确认的 ready 版本执行只读交接。目标已打开时应匹配唯一的完整路径。同名不同目录、已关闭会话和空窗口不能被选中。目标未打开时应报告 not_open，新建目标尚未创建时应报告 not_created。两者都不能复用其他会话。

草案、冲突、接收前需求发生变化、连接不可用或目标有歧义时应停止。预检只表示当前可读取需求且 CLI 已连通。实际接收要核对版本、任务和用户授权，画板属于后续工作。

## 嘉立创 EDA 实际工程

使用 [easyboard 公开 AHT20 示例的固定版本](https://github.com/gjjjjjjjjjy/easyboard/tree/87c1af1480586c19d7d86e13b8f33b31274b80f9/examples/aht20-node/eda-project)，保存索引和 sch 目录的原始相对结构。以下命令假定放在仓库旁的 eda-project 目录。运行只读取本地文件。

```sh
python skills/jlc-spec-guard/scripts/project_context.py ../eda-project/aht20-node.eprj3
```

预期 P1 有 14 个带位号的器件，含 U1 STM32F103C8T6 和 U3 AHT20，标签含 SDA、SCL。P2 有 11 个，含 J1 TYPE-C-31-M-12。标签不足以判断实际连通、引脚空闲或供电余量。

在 Codex 中发送 `$jlc-spec-guard 离线分析 ../eda-project/aht20-node.eprj3。旧板想加 OLED 显示温湿度，保留原传感器和固件，屏幕还没买，先保存草案。`

在 Codex 中独立试用得到 draft，5 条要求、6 项阻塞。草案引用了原传感器所在图页及位号，列出能否新增显示驱动、显示接口和供电余量等待确认事项。复现以事实与判断为准，条目拆分可以不同。空白工程或缺失图页应得到 issues 和退出码 2。

## 立创开源硬件平台

```sh
python skills/jlc-spec-guard/scripts/oshwhub.py 小夜灯 RS485
python skills/jlc-spec-guard/scripts/oshwhub.py --project https://oshwhub.com/sanby/project_hnotchsd
python skills/jlc-spec-guard/scripts/oshwhub.py --project https://oshwhub.com/ctrl_z/project_gdowjmcw
```

列表会变化。候选为空时按脚本返回的站内链接补查。两页分别说明触摸灯的供电方式和串口服务器的隔离接口。核对当前项目的负载和使用环境，不能由前者推断充电性能，也不能将后者的指标直接当作用户需求。

[赛事规则](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)
