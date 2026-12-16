# 引脚网络核验输入

契约和工程读数使用 UTF-8 JSON。运行核验时，`constraints` 至少包含一条确认过的检查。位号、引脚编号和网络均为字符串。两侧编号或位号有差异时，在端点补充 `pcb_pin` 或 `pcb_ref`，依据实际符号和封装建立映射。

```json
{
  "constraints": [
    {"id": "PWR-01", "ref": "U1", "pin": "3", "net": "+5V", "source": "已确认的模块引脚资料"},
    {
      "id": "DATA-01",
      "kind": "same_net",
      "source": "确认的信号连线",
      "endpoints": [
        {"ref": "U1", "pin": "4", "pcb_pin": "A4"},
        {"ref": "J1", "pin": "2"}
      ]
    }
  ],
  "open_questions": []
}
```

默认检查 `pin_net` 比对约定的网络名。`same_net` 和 `different_net` 分别检查每份文档中两个端点的网表连接或分离关系。两个端点都要有非空网络，两份文档的自动网名允许不同。工程读数分别记录原理图与 PCB 实际导出的网络。

```json
{
  "schematic": {"U1": {"3": "+5V", "4": "SIGNAL"}, "J1": {"2": "SIGNAL"}},
  "pcb": {"U1": {"3": "+5V", "A4": "SIGNAL"}, "J1": {"2": "SIGNAL"}}
}
```

如果未读取到这个引脚，省略对应键。确认引脚未连接时，将值设为 `null`。原理图与预期不符时报告 `contract_mismatch`。如果两个端点的关系在一侧符合要求、另一侧不符合，报告 `pcb_mismatch`。对于 `pin_net`，两侧读到的网络名不同会报告 `pcb_mismatch`。

可以通过 `--session` 直接读取已打开的嘉立创 EDA CLI 会话。用 `--evidence-out` 保存同一板子的原理图和 PCB 原始网表，再和工程版本一起归档。若有多个板子，加 `--board <板名>`。读取期间保持对应工程版本稳定。脚本结果适用于网表中的连接约束，PCB 实际走线是否完成仍需对应的 DRC 或连通性证据。
