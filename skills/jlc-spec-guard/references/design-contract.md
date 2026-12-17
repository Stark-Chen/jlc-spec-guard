# 设计需求书 v2

先把愿望拆成能分别失败的行为，按原话核对遗漏。交付时概括状态、关键决定、阻塞和可开展的工作。保存或请求 JSON 时按[字段定义](../assets/hardware-spec.schema.json)组织。

- `version` 为 2，`goal` 描述场景，`intents` 列出稳定且不重复的目标短语。每个短语都要原样出现于至少一条要求或问题的 `covers` 中。
- `requirements` 每项包含稳定 `id`、`requirement`、`source`、`basis`、`acceptance`、`covers`。可用 `depends_on` 记录依赖的需求编号。来源分别为用户确认 confirmed、明确授权代选 delegated、有针对本项目的硬性依据 evidence。写明授权范围或资料版本、页码、位号。外部项目和估算只能作为建议或背景。
- `open_questions` 每项写 `question`、`affects`、布尔 `blocking`、`covers` 和 `kind`。确定冲突 conflict 必须阻塞；风险 risk、信息缺口 missing、候选建议 proposal 按影响判断。写明要什么证据才能关闭。假设及其来源标进问题或交接摘要。
- `reference_projects` 可选，每条用 name、author、url、evidence、observation、difference，链接只用已打开项目的公开规范地址。
- `status` 有确定冲突为 conflict，其次有阻塞项或未被正式要求覆盖的意图为 draft，其余为 ready。凡关键工况、真实依据或通过标准还缺失，必须列阻塞项。ready 只表示约定范围可交接。用 `handoff` 限定下游可做的工作和前置条件。

## 验收的反例检查

对每项写出“给定工况，执行动作，观察什么，如何算通过”。主动构造能骗过验收的失败样机。例如灯在接线时由电池放电维持，拔线不闪也不能证明边充边亮。确认是否要求最高档也净充电。若要求，约定输入能力、亮度、电池荷电区间、温度和时长，同时检查灯亮与电池端净充入量。仅看到充电指示灯不足以判断。

## 变更和检查

1. 先读旧版，复用编号、既有资料和未解决问题。旧版缺 version 时，根据原始证据补字段。无法确认的旧条目保留原文和编号线索，列阻塞，保留原件直至确认。旧引用不明时保留在交接摘要并标明待核。首次迁移先整理等价基线再比较。
2. 只按用户要求改动。追踪上下游依赖，检查隐性关联。例如 USB 改电池会改变亮度、续航、尺寸、环境、预算与验收。更新受影响的验收，仍适用时用 `reviewed` 列表记录本次 {id, reason}。取消的编号永久存入 `retired_ids`，用户明确取消的意图记入 `retired_intents`，说明原因。旧阻塞项只有在证据补齐或需求取消后关闭。
3. 移除或降级旧阻塞项时按原问题在 `resolved` 记录 {question, reason}，写出确认来源或替代问题。若重新打开，移除已关闭标记。
4. 保存前用同目录唯一临时文件写候选稿，运行 `python scripts/validate_spec.py 候选稿.json --previous 原版.json`，初版省略 --previous。退出 2 表示内容错误，修正后重试。退出 0 可含草案，要求正式交接时加 --require-ready，未就绪返回 1。用原件内容再次比对，防止覆盖并发编辑，验证成功后原子替换。检查器只能核对声明过的映射和依赖，需另行逐句核对原话、参数事实和验收有效性。

```json
{
  "version": 2,
  "goal": "Type-C 小夜灯，接线边充边亮，拔线继续亮",
  "status": "draft",
  "intents": [
    "5 V 供电",
    "边充边亮",
    "拔线继续亮"
  ],
  "requirements": [
    {
      "id": "USB-01",
      "requirement": "Type-C 固定 5 V 取电，仅供电",
      "source": "用户确认输入条件",
      "basis": "confirmed",
      "acceptance": "接入符合约定供电能力的 5 V 电源，正反插均可点亮，无需数据连接。",
      "covers": [
        "5 V 供电"
      ]
    },
    {
      "id": "PWR-01",
      "requirement": "拔线后切到电池供电，肉眼看不到闪烁",
      "source": "用户确认切换体验",
      "basis": "confirmed",
      "acceptance": "电池电量充足，接线亮灯时拔线，观察切换瞬间无可见闪烁，灯继续亮。",
      "covers": [
        "拔线继续亮"
      ],
      "depends_on": [
        "USB-01"
      ]
    }
  ],
  "open_questions": [
    {
      "kind": "missing",
      "question": "最高亮度时也必须给未充满的电池净充电，还是允许调暗后再充？",
      "affects": "决定供电与亮度预算。需明确输入电流、亮度档位、电芯允许的充电条件及观察时长。",
      "blocking": true,
      "covers": [
        "边充边亮"
      ]
    }
  ],
  "reference_projects": [],
  "handoff": "先确认亮度和电池规格。若要求净充电，在允许充电的电量和温度范围内，按约定档位与时长测电池端净充入量，同时确认灯亮。"
}
```
