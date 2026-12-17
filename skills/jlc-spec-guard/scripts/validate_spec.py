"""Check declared intent coverage, blocking issues and revision impact."""
import argparse
import json
from pathlib import Path
import re


SCHEMA = Path(__file__).resolve().parents[1] / "assets/hardware-spec.schema.json"


def check_fields(value, rule, location="$"):
    """Apply the field constraints used in our bundled schema without dependencies."""
    types = {"object": dict, "array": list, "integer": int, "string": str, "boolean": bool}
    kind = rule["type"]
    if type(value) is not types[kind]:
        raise ValueError(f"{location} 应为 {kind}")
    if "const" in rule and value != rule["const"]:
        raise ValueError(f"{location} 应为 {rule['const']}")
    if "enum" in rule and value not in rule["enum"]:
        raise ValueError(f"{location} 应选自 {rule['enum']}")
    if "pattern" in rule and not re.search(rule["pattern"], value):
        raise ValueError(f"{location} 为空或格式错误")
    if kind == "object":
        for key in rule["required"]:
            if key not in value:
                raise ValueError(f"{location} 缺少 {key}")
        for key, child in rule["properties"].items():
            if key in value:
                check_fields(value[key], child, f"{location}.{key}")
    if kind == "array":
        if len(value) < rule.get("minItems", 0):
            raise ValueError(f"{location} 条目不足")
        for index, item in enumerate(value):
            check_fields(item, rule["items"], f"{location}[{index}]")


def by_id(items):
    result = {}
    for item in items:
        key = item["id"]
        if key in result or key.strip() != key:
            raise ValueError(f"重复编号或编号带空格：{key}")
        result[key] = item
    return result


def revision_issues(spec, previous, current):
    old = by_id(previous["requirements"])
    resolved = {item["question"] for item in spec.get("resolved", [])}
    blocking = {item["question"] for item in spec["open_questions"] if item["blocking"]}
    for issue in previous.get("open_questions", []):
        if issue["blocking"] and issue["question"] not in blocking | resolved:
            yield f"旧阻塞项缺少关闭依据：{issue['question']}"
    removed = set(previous.get("intents", [])) - set(spec["intents"])
    if removed - set(spec.get("retired_intents", [])):
        yield "旧意图消失，请恢复或在 retired_intents 登记用户取消的意图"
    retired = set(spec.get("retired_ids", []))
    missing = (old.keys() - current.keys()) | set(previous.get("retired_ids", []))
    if missing - retired:
        yield "旧编号消失，请恢复条目或在 retired_ids 登记取消的编号"
    changed = set(old) ^ set(current)
    for key in old.keys() & current.keys():
        if old[key] != current[key]:
            changed.add(key)
    # Follow both versions so deleting an edge cannot silence a downstream review.
    affected = changed.copy()
    pending = list(changed)
    dependents = {}
    for item in [*old.values(), *current.values()]:
        for key in item.get("depends_on", []):
            dependents.setdefault(key, set()).add(item["id"])
    while pending:
        key = pending.pop()
        discovered = dependents.get(key, set()) - affected
        affected.update(discovered)
        pending.extend(discovered)
    reviews = by_id(spec.get("reviewed", []))
    for key in sorted(affected & current.keys() & old.keys()):
        before, after = old[key], current[key]
        needs_review = before["requirement"] != after["requirement"] or any(
            parent in affected for parent in before.get("depends_on", []) + after.get("depends_on", [])
        )
        if needs_review and before["acceptance"] == after["acceptance"]:
            if key not in reviews or reviews[key] in previous.get("reviewed", []):
                yield f"{key} 受变更影响，需更新验收或在 reviewed 说明本次复核依据"


def validate(spec, previous=None):
    if not isinstance(spec, dict):
        raise ValueError("需求书必须是 JSON 对象")
    if "version" not in spec:
        raise ValueError("旧版需求书：保留原编号与内容，补齐意图、依据、状态后按 v2 检查")
    check_fields(spec, json.loads(SCHEMA.read_text(encoding="utf-8")))
    current = by_id(spec["requirements"])
    intents = set(spec["intents"])
    errors = []
    if len(intents) != len(spec["intents"]):
        errors.append("原始意图重复")
    if intents & set(spec.get("retired_intents", [])):
        errors.append("当前意图也被标记为取消")
    if current.keys() & set(spec.get("retired_ids", [])):
        errors.append("已取消的需求编号被复用")
    if by_id(spec.get("reviewed", [])).keys() - current.keys():
        errors.append("复核记录引用了不存在的条目")
    covered = set()
    for key, item in current.items():
        covered.update(item["covers"])
        deps = set(item.get("depends_on", []))
        if key in deps or deps - current.keys():
            errors.append(f"{key} 依赖自身或不存在的需求")
    questions = spec["open_questions"]
    active = {item["question"] for item in questions if item["blocking"]}
    if active & {item["question"] for item in spec.get("resolved", [])}:
        errors.append("同一问题同时被标记为阻塞和已关闭")
    mapped = covered.copy()
    for question in questions:
        mapped.update(question["covers"])
        if question["kind"] == "conflict" and not question["blocking"]:
            errors.append("确定冲突必须阻塞交接")
    if mapped - intents:
        errors.append(f"引用了未声明的意图：{sorted(mapped - intents)}")
    if intents - mapped:
        errors.append(f"原始意图没有对应需求或问题：{sorted(intents - mapped)}")
    status = "ready"
    if intents - covered or any(q["blocking"] for q in questions):
        status = "draft"
    if any(q["kind"] == "conflict" for q in questions):
        status = "conflict"
    if spec["status"] != status:
        errors.append(f"声明状态不符，应为 {status}")
    if previous is not None:
        if not isinstance(previous, dict):
            raise ValueError("旧需求书必须是 JSON 对象")
        try:
            errors.extend(revision_issues(spec, previous, current))
        except (TypeError, KeyError, AttributeError) as error:
            raise ValueError("旧需求书无法比较，请检查编号和字段") from error
    if errors:
        raise ValueError("；".join(errors))
    return {"status": status, "unresolved_intents": sorted(intents - covered),
            "blocking": [q["question"] for q in questions if q["blocking"]]}


def read_spec(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--require-ready", action="store_true")
    args = parser.parse_args()
    try:
        previous = read_spec(args.previous) if args.previous else None
        result = validate(read_spec(args.file), previous)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.require_ready and result["status"] != "ready":
            raise SystemExit(1)
    except (ValueError, OSError) as error:
        parser.exit(2, f"校验失败：{error}\n")
