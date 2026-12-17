"""Small, deterministic bounds. Inputs must refer to the same operating point."""
import argparse
import json
import math


def power(input_v, input_a, output_v, output_a, efficiency=1.0):
    values = (input_v, input_a, output_v, output_a, efficiency)
    if not all(math.isfinite(x) and x > 0 for x in values) or efficiency > 1:
        raise ValueError("电压、电流须为正数，效率须在 (0, 1] 内")
    supply = input_v * input_a
    load = output_v * output_a
    available = supply * efficiency
    if load > supply and not math.isclose(load, supply):
        status = "impossible_even_ideal"
    elif load > available and not math.isclose(load, available):
        status = "exceeds_estimate"
    elif math.isclose(load, available):
        status = "no_margin"
    else:
        status = "within_bound"
    return dict(input_w=supply, available_w=available, required_w=load,
                margin_w=available-load, status=status)


def battery(usable_mah, target_days, active_ma, active_s, period_s, idle_ma):
    values = (usable_mah, target_days, active_ma, active_s, period_s, idle_ma)
    if not all(math.isfinite(x) and x >= 0 for x in values):
        raise ValueError("参数必须为非负有限数")
    if not usable_mah or not target_days or not period_s or active_s > period_s:
        raise ValueError("容量、目标天数、周期须为正，活动时长不能超过周期")
    duty = active_s / period_s
    average = active_ma * duty + idle_ma * (1 - duty)
    if average == 0:
        raise ValueError("平均电流为零，无法估算续航")
    limit = usable_mah / (24 * target_days)
    days = usable_mah / average / 24
    return dict(average_ma=average, allowed_ma=limit, estimated_days=days,
                budget_ratio=average / limit, meets_estimate=days >= target_days)


def recording(samples_hz, bytes_per_sample, hours, capacity_mb):
    values = (samples_hz, bytes_per_sample, hours, capacity_mb)
    if not all(math.isfinite(x) and x > 0 for x in values):
        raise ValueError("采样率、字节数、时长、容量均须为正")
    rate = samples_hz * bytes_per_sample
    size = rate * hours * 3600 / 1_000_000
    return dict(bytes_per_second=rate, required_mb=size,
                max_hours=capacity_mb * 1_000_000 / rate / 3600,
                fits_raw_data=size <= capacity_mb)


def resources(total, reserved, needed):
    if any(type(x) is not int or x < 0 for x in (total, reserved, needed)):
        raise ValueError("资源数量须为非负整数")
    if reserved > total:
        raise ValueError("已占数量大于总量，请核对资源口径")
    remaining = total - reserved - needed
    return dict(remaining=remaining, shortfall=max(0, -remaining))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for function, params in (
        (power, "input_v input_a output_v output_a"),
        (battery, "usable_mah target_days active_ma active_s period_s idle_ma"),
        (resources, "total reserved needed"),
        (recording, "samples_hz bytes_per_sample hours capacity_mb"),
    ):
        command = commands.add_parser(function.__name__)
        command.set_defaults(run=function)
        for name in params.split():
            command.add_argument(name, type=int if function is resources else float)
        if function is power:
            command.add_argument("--efficiency", type=float, default=1.0)
    args = vars(parser.parse_args())
    try:
        run = args.pop("run")
        print(json.dumps(run(**args), allow_nan=False))
    except (ValueError, ArithmeticError) as error:
        parser.error(str(error))
