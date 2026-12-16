"""Read schematic and PCB netlists through the EasyEDA Pro CLI."""

import json
from pathlib import Path
import subprocess


def parse_netlist(netlist, label):
    components = netlist.get("components") if isinstance(netlist, dict) else None
    if not isinstance(components, dict):
        raise ValueError(f"{label}: the JLCEDA netlist has no components map")
    result = {}
    for component in components.values():
        properties = component.get("props") if isinstance(component, dict) else None
        if not isinstance(properties, dict):
            raise ValueError(f"{label}: a component has no properties map")
        reference = properties.get("Designator")
        if not isinstance(reference, str) or not reference.strip():
            continue
        pins = component.get("pinInfoMap")
        if not isinstance(pins, dict):
            raise ValueError(f"{label}.{reference}: the JLCEDA netlist has no pinInfoMap")
        pin_nets = result.setdefault(reference, {})
        for pin in pins.values():
            if not isinstance(pin, dict):
                raise ValueError(f"{label}.{reference}: invalid pin entry")
            number, net = pin.get("number"), pin.get("net")
            if not isinstance(number, str) or not number.strip() or not isinstance(net, str):
                raise ValueError(f"{label}.{reference}: invalid pin number or network")
            net = net if net.strip() else None
            if number in pin_nets and pin_nets[number] != net:
                raise ValueError(f"{label}.{reference}.{number}: conflicting networks")
            pin_nets[number] = net
    return result


def read_project(session, board, cli):
    script = Path(__file__).with_name("read_netlists.js")
    command = [
        cli, "invoke", "--session", session, "--timeout", "45000",
        "--code-file", str(script), "--args", json.dumps({"board": board}),
    ]
    try:
        result = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=55)
    except subprocess.TimeoutExpired as error:
        raise ValueError("EasyEDA CLI did not respond. Check the editor session.") from error
    try:
        response = json.loads(result.stdout)
    except ValueError as error:
        detail = result.stderr.strip() or "no JSON response"
        raise ValueError(f"EasyEDA CLI: {detail}") from error
    if result.returncode or not isinstance(response, dict) or response.get("ok") is not True:
        detail = response.get("error") if isinstance(response, dict) else None
        raise ValueError(f"EasyEDA CLI: {detail or result.stderr.strip() or 'invocation failed'}")
    evidence = response.get("value")
    if not isinstance(evidence, dict) or not isinstance(evidence.get("metadata"), dict):
        raise ValueError("EasyEDA CLI did not return project evidence")
    return {
        label: parse_netlist(evidence.get(label), label)
        for label in ("schematic", "pcb")
    }, evidence
