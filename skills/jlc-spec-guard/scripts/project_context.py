"""Read saved EasyEDA Pro folder projects. Never write to the project."""
import argparse
import json
from collections import defaultdict
from pathlib import Path


def page_records(path, sheet_id):
    """Ignore embedded library documents and apply record deletions."""
    records = {}
    in_page = found = False
    with path.open(encoding="utf-8-sig") as source:
        for number, line in enumerate(source, 1):
            if not line.strip():
                continue
            header, separator, payload = line.rstrip().partition("||")
            try:
                if not separator:
                    raise ValueError("缺少记录分隔符")
                head = json.loads(header)
                kind = head["type"]
                if kind != "DOCHEAD" and not in_page:
                    continue
                body = payload.removesuffix("|")
                data = json.loads(body) if body else None
                if kind == "DOCHEAD":
                    in_page = data["docType"] == "SCH_PAGE"
                    if in_page:
                        if data.get("uuid") != sheet_id or found:
                            raise ValueError("图页与工程索引不一致")
                        found = True
                elif kind in {"COMPONENT", "ATTR", "WIRE", "NETLABEL", "PORT"}:
                    key = kind, head["id"]
                    if data is None:
                        records.pop(key, None)
                    elif isinstance(data, dict):
                        records[key] = (number, data)
                    else:
                        raise ValueError("记录格式异常")
            except (ValueError, TypeError, KeyError) as error:
                raise ValueError(f"{path.name}:{number} {error}") from error
    if not found:
        raise ValueError("未找到 SCH_PAGE")
    return records


def summarize(records):
    properties = defaultdict(dict)
    labels = set()
    components = []
    for (kind, _), (_, item) in records.items():
        if kind == "ATTR":
            parent = item.get("parentId")
            key = item.get("key")
            value = item.get("value")
            if ("COMPONENT", parent) in records:
                properties[parent][key] = value
            if key in {"Global Net Name", "NET"} and any(
                (owner, parent) in records for owner in ("WIRE", "COMPONENT", "NETLABEL", "PORT")
            ):
                if isinstance(value, str) and value.strip():
                    labels.add(value.strip())
        elif kind in {"PORT", "NETLABEL"}:
            label = item.get("name")
            if isinstance(label, str) and label.strip():
                labels.add(label.strip())
    for identifier, attrs in properties.items():
        designator = attrs.get("Designator")
        if not isinstance(designator, str) or not designator.strip():
            continue
        line, data = records["COMPONENT", identifier]
        part = attrs.get("Manufacturer Part") or data.get("partId")
        components.append({"ref": designator.strip(), "part": part,
                           "value": attrs.get("Value"), "line": line})
    return {"components": components, "labels": sorted(labels)}


def inspect_project(index):
    if index.suffix.lower() != ".eprj3":
        raise ValueError("需要文件夹工程的 .eprj3 索引文件")
    project = json.loads(index.read_text(encoding="utf-8-sig"))
    if not isinstance(project, dict) or project.get("format") != "folder":
        raise ValueError("不支持该工程格式")
    root = index.resolve().parent
    profile = project.get("profile")
    if not isinstance(profile, dict) or not all(
        isinstance(profile.get(field), dict) for field in ("sheets", "schematics")
    ):
        raise ValueError("工程索引缺少有效的图页或原理图目录")
    pages = []
    issues = []
    for uid, sheet in profile["sheets"].items():
        try:
            name = profile["schematics"][sheet["schematic_uuid"]]["name"]
            title = sheet["title"]
            for segment in (name, title):
                if not segment or Path(segment).name != segment or segment in (".", ".."):
                    raise ValueError("索引中的图页路径无效")
            path = (root / "sch" / name / (title + ".esch2")).resolve()
            if not path.is_relative_to(root):
                raise ValueError("图页超出工程目录")
            records = page_records(path, uid)
            pages.append({"sheet": f"{name}/{title}", **summarize(records)})
        except OSError as error:
            issues.append(f"图页 {len(pages) + len(issues) + 1} 文件不可读：{error.strerror}")
        except (ValueError, TypeError, KeyError) as error:
            issues.append(f"图页 {len(pages) + len(issues) + 1} 读取失败：{error}")
    if not pages:
        issues.append("没有可读取的图页")
    elif not any(p["components"] for p in pages):
        issues.append("未识别到带位号的器件，请核对工程版本或提供器件资料")
    return {"pages": pages, "issues": issues}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    try:
        result = inspect_project(parser.parse_args().index)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(2 if result["issues"] else 0)
    except OSError as error:
        parser.exit(2, f"无法读取工程文件：{error.strerror}\n")
    except (ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"无法读取工程：{error}\n")
