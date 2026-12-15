"""Check agreed pin networks against schematic and PCB readbacks."""

import argparse
import json
from pathlib import Path
import sys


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


def check_constraints(contract, project):
    constraints = contract.get("constraints")
    if not isinstance(constraints, list) or not constraints:
        raise ValueError("constraints: at least one constraint is required")
    schematic = read_nets(project, "schematic")
    pcb = read_nets(project, "pcb")
    seen = set()
    results = []
    for constraint in constraints:
        fields = ("id", "ref", "pin", "net", "source")
        if not isinstance(constraint, dict) or any(
            not isinstance(constraint.get(field), str) or not constraint[field].strip()
            for field in fields
        ):
            raise ValueError("each constraint needs nonempty id, ref, pin, net and source strings")
        check_id, reference, pin, expected, source = (constraint[field] for field in fields)
        if check_id in seen:
            raise ValueError(f"duplicate constraint id: {check_id}")
        seen.add(check_id)

        schematic_pins = schematic.get(reference, {})
        pcb_pins = pcb.get(reference, {})
        schematic_net = schematic_pins.get(pin)
        pcb_net = pcb_pins.get(pin)
        missing = [name for name, pins in (("schematic", schematic_pins), ("pcb", pcb_pins))
                   if pin not in pins]
        findings = []
        if missing:
            findings.append("insufficient_evidence")
        if pin in schematic_pins and schematic_net != expected:
            findings.append("contract_mismatch")
        if not missing and pcb_net != schematic_net:
            findings.append("pcb_mismatch")
        results.append({
            "id": check_id,
            "ref": reference,
            "pin": pin,
            "expected": expected,
            "source": source,
            "schematic": schematic_net,
            "pcb": pcb_net,
            "missing": missing,
            "findings": findings,
        })
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("readback", type=Path)
    args = parser.parse_args()
    try:
        checks = check_constraints(load_object(args.contract), load_object(args.readback))
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    passed = all(not check["findings"] for check in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
