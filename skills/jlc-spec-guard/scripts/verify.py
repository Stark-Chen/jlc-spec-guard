"""Check agreed pin networks against schematic and PCB readbacks."""

import argparse
import json
from pathlib import Path
import sys

from eda_readback import read_project


def load_object(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: a JSON object is required")
    return data


def read_nets(project, name):
    nets = project.get(name)
    if not isinstance(nets, dict):
        raise ValueError(f"{name}: an object mapping references to pins is required")
    for reference, pins in nets.items():
        if not isinstance(pins, dict):
            raise ValueError(f"{name}.{reference}: a pin mapping is required")
        for pin, net in pins.items():
            if net is not None and (not isinstance(net, str) or not net.strip()):
                raise ValueError(f"{name}.{reference}.{pin}: expected a net name or null")
    return nets


def read_endpoint(endpoint):
    if not isinstance(endpoint, dict):
        raise ValueError("each endpoint must be an object")
    pairs = []
    for reference_key, pin_key in (("ref", "pin"), ("pcb_ref", "pcb_pin")):
        reference = endpoint.get(reference_key, endpoint.get("ref"))
        pin = endpoint.get(pin_key, endpoint.get("pin"))
        if any(not isinstance(value, str) or not value.strip() for value in (reference, pin)):
            raise ValueError("endpoint references and pin numbers must be nonempty strings")
        pairs.append((reference, pin))
    return pairs


def read_connection(nets, endpoints):
    readings = []
    for reference, pin in endpoints:
        pins = nets.get(reference, {})
        readings.append({
            "ref": reference,
            "pin": pin,
            "net": pins.get(pin),
            "present": pin in pins,
        })
    return readings


def connection_findings(schematic, pcb, schematic_matches, pcb_matches):
    missing = [
        label for label, readings in (("schematic", schematic), ("pcb", pcb))
        if any(not reading["present"] for reading in readings)
    ]
    findings = []
    if missing:
        findings.append("insufficient_evidence")
    if "schematic" not in missing and not schematic_matches:
        findings.append("contract_mismatch")
    if not missing and pcb_matches != schematic_matches:
        findings.append("pcb_mismatch")
    return missing, findings


def check_net_relation(constraint, schematic, pcb, kind):
    endpoints = constraint.get("endpoints")
    if not isinstance(endpoints, list) or len(endpoints) != 2:
        raise ValueError(f"{kind} requires two endpoints")
    schematic_endpoints, pcb_endpoints = zip(*(read_endpoint(endpoint) for endpoint in endpoints))
    if len(set(schematic_endpoints)) != 2 or len(set(pcb_endpoints)) != 2:
        raise ValueError(f"{kind} endpoints must be distinct in both documents")
    schematic_readings = read_connection(schematic, schematic_endpoints)
    pcb_readings = read_connection(pcb, pcb_endpoints)

    def matches(readings):
        first, second = (reading["net"] for reading in readings)
        if first is None or second is None:
            return False
        return (first == second) == (kind == "same_net")

    missing, findings = connection_findings(
        schematic_readings, pcb_readings, matches(schematic_readings), matches(pcb_readings)
    )
    return {
        "kind": kind,
        "schematic": schematic_readings,
        "pcb": pcb_readings,
        "missing": missing,
        "findings": findings,
    }


def check_named_net(constraint, schematic, pcb):
    schematic_endpoint, pcb_endpoint = read_endpoint(constraint)
    expected = constraint.get("net")
    if not isinstance(expected, str) or not expected.strip():
        raise ValueError("pin_net requires a nonempty net name")
    schematic_reading = read_connection(schematic, [schematic_endpoint])[0]
    pcb_reading = read_connection(pcb, [pcb_endpoint])[0]
    schematic_net, pcb_net = schematic_reading["net"], pcb_reading["net"]
    missing, findings = connection_findings(
        [schematic_reading], [pcb_reading], schematic_net == expected, pcb_net == expected
    )
    if not missing and pcb_net != schematic_net and "pcb_mismatch" not in findings:
        findings.append("pcb_mismatch")
    return {
        "ref": schematic_endpoint[0],
        "pin": schematic_endpoint[1],
        "pcb_ref": pcb_endpoint[0],
        "pcb_pin": pcb_endpoint[1],
        "expected": expected,
        "schematic": schematic_net,
        "pcb": pcb_net,
        "missing": missing,
        "findings": findings,
    }


def check_constraints(contract, project):
    constraints = contract.get("constraints")
    if not isinstance(constraints, list) or not constraints:
        raise ValueError("constraints: at least one constraint is required")
    schematic = read_nets(project, "schematic")
    pcb = read_nets(project, "pcb")
    seen = set()
    results = []
    for constraint in constraints:
        if not isinstance(constraint, dict) or any(
            not isinstance(constraint.get(field), str) or not constraint[field].strip()
            for field in ("id", "source")
        ):
            raise ValueError("each constraint needs nonempty id and source strings")
        check_id = constraint["id"]
        if check_id in seen:
            raise ValueError(f"duplicate constraint id: {check_id}")
        seen.add(check_id)
        kind = constraint.get("kind", "pin_net")
        if kind == "pin_net":
            result = check_named_net(constraint, schematic, pcb)
        elif kind in ("same_net", "different_net"):
            result = check_net_relation(constraint, schematic, pcb, kind)
        else:
            raise ValueError(f"{check_id}: unsupported check kind: {kind}")
        results.append({"id": check_id, "source": constraint["source"], **result})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("readback", type=Path, nargs="?")
    parser.add_argument("--session", help="EasyEDA Pro CLI session ID")
    parser.add_argument("--board", help="board name in a project with multiple boards")
    parser.add_argument("--cli", default="lceda-pro", help="path to the EasyEDA Pro CLI")
    parser.add_argument("--evidence-out", type=Path, help="save raw CLI evidence as JSON")
    args = parser.parse_args()
    if bool(args.readback) == bool(args.session):
        parser.error("supply either a readback file or --session")
    if not args.session and (args.board or args.evidence_out):
        parser.error("--board and --evidence-out require --session")
    try:
        contract = load_object(args.contract)
        evidence = None
        if args.session:
            project, evidence = read_project(args.session, args.board, args.cli)
            if args.evidence_out:
                # Exclusive creation keeps an existing contract, report, or project file intact.
                with args.evidence_out.open("x", encoding="utf-8") as output:
                    json.dump(evidence, output, ensure_ascii=False, indent=2)
        else:
            project = load_object(args.readback)
        checks = check_constraints(contract, project)
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    passed = all(not check["findings"] for check in checks)
    report = {
        "passed": passed,
        "scope": "connectivity_constraints",
        "checks": checks,
    }
    if evidence:
        report["project"] = evidence["metadata"]
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
