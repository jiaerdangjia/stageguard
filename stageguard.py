"""Deterministic preflight for one local job. No process launch or system probes."""
import argparse
import json
import sys
import time
from pathlib import Path


def _strict(obj, keys):
    if type(obj) is not dict or set(obj) != set(keys.split()):
        raise ValueError("required fields: " + keys)


def _integer(value, minimum=0):
    if type(value) is not int or not minimum <= value <= 2**63 - 1:
        raise ValueError("expected an integer in range " + str(minimum) + "..9223372036854775807")
    return value


def decide(data, now):
    """Return all applicable reasons. Times are Unix seconds, sizes are MiB."""
    _integer(now)
    _strict(data, "job host policy windows")
    job, host, policy = (data[k] for k in ("job", "host", "policy"))
    _strict(job, "duration_s memory_mib disk_mib gpu")
    _strict(host, "sampled_at available_mib free_disk_mib swap_growth_mib gpu_busy_pct busy")
    _strict(policy, "max_age_s memory_floor_mib disk_floor_mib swap_limit_mib gpu_limit_pct buffer_s")
    if type(job["gpu"]) is not bool or type(host["busy"]) is not bool:
        raise ValueError("gpu and busy must be booleans")
    for k, value in policy.items():
        _integer(value, 1 if k == "max_age_s" else 0)
    if policy["gpu_limit_pct"] > 100:
        raise ValueError("invalid GPU threshold")
    for k in ("memory_mib", "disk_mib"):
        _integer(job[k])
    end = now + _integer(job["duration_s"], 1) + policy["buffer_s"]
    _integer(end)
    failures = []
    age = now - _integer(host["sampled_at"])
    if age < 0 or age > policy["max_age_s"]:
        failures.append("invalid_sample_age")
    if host["busy"]:
        failures.append("busy")
    if type(data["windows"]) is not list:
        raise ValueError("windows must be an array")
    for window in data["windows"]:
        _strict(window, "start end")
        if _integer(window["start"]) >= _integer(window["end"]):
            raise ValueError("empty or reversed window")
        if now < window["end"] and window["start"] < end:
            if "protected_window" not in failures:
                failures.append("protected_window")
    for metric, limit, mode in (
        ("available_mib", job["memory_mib"] + policy["memory_floor_mib"], "min"),
        ("free_disk_mib", job["disk_mib"] + policy["disk_floor_mib"], "min"),
        ("swap_growth_mib", policy["swap_limit_mib"], "max"),
        ("gpu_busy_pct", policy["gpu_limit_pct"], "max"),
    ):
        value = host[metric]
        if value is not None:
            _integer(value)
            if metric == "gpu_busy_pct" and value > 100:
                raise ValueError("invalid GPU sample")
        if metric == "gpu_busy_pct" and not job["gpu"]:
            continue
        if value is None:
            failures.append("unknown_" + metric)
        elif (value < limit if mode == "min" else value > limit):
            failures.append(metric)
    return {"decision": "defer" if failures else "allow", "reasons": failures,
            "sample_age_s": age, "protected_until": end}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="JSON file or - for stdin")
    parser.add_argument("--now", type=int, help="Unix seconds for replay only")
    args = parser.parse_args()
    try:
        if args.file == "-":
            raw = sys.stdin.buffer.read(65537)
        else:
            with Path(args.file).open("rb") as source:
                raw = source.read(65537)
        if len(raw) > 65536:
            raise ValueError("input exceeds 64 KiB")
        data = json.loads(raw, object_pairs_hook=unique)
        result = decide(data, int(time.time()) if args.now is None else args.now)
        print(json.dumps(result, sort_keys=True))
        return int(result["decision"] != "allow")
    except (ValueError, OSError, RecursionError) as error:
        print(json.dumps({"decision": "invalid", "error": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
