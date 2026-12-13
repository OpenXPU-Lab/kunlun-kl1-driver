#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Recompute the strict SSE tail-latency crossover from public receipts."""

from argparse import ArgumentParser
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re
from statistics import median


LANES = {"01": (0,), "10": (1,), "duplex": (0, 1)}
BLOCKS = ("legacy", "short", "short", "legacy"), ("short", "legacy", "legacy", "short")
PHASES = ("prepared", "remove_stock", "insert_candidate", "candidate_ready", "trial", "drained",
          "remove_candidate", "restore_stock", "stock_ready", "stock_verified")
STOCK = "8CF75387174F7A3E77321BC"
CANDIDATE = "1F175B6CB4A9F1FF372B302"
ZERO = "0 0 cbf29ce484222325"
PIN = re.compile("[0-9a-f]{64}")
RECEIPT = re.compile("(0|[1-9][0-9]{0,19}) (0|[1-9][0-9]{0,19}) [0-9a-f]{16}")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def phases(window):
    names, times = zip(*window["events"], strict=True)
    need(names == PHASES and times[0] == 0 and all(a < b for a, b in zip(times, times[1:])),
         "tail transaction order")
    need(window["idle_and_unchanged_services"] is True and window["safe_to_unload"] is True
         and window["locks"] == 2 and window["loaded_srcversions"] == [STOCK, CANDIDATE, STOCK]
         and window["module_operations"] == [0]*6, "tail retirement")
    need(window["candidate_sha256"] == "6ca78011300b85c881a1a623ff96fb546d6c43d50ad62609c963680c7bf71171"
         and window["candidate_build_id"] == "e9f4f4cd75387766a9eee4ae5a801d81116bef7f"
         and window["xre_sha256"] == "9eb81f80bf6be8c9d003afe27c4ecefa6aa50db4c92b0d3f9f2973dd721c09a0",
         "tail module or SDK provenance")
    return times[-1], times[5] - times[4]


def numbers(row):
    match = RECEIPT.fullmatch(row)
    need(match is not None, "tail receipt format")
    result = tuple(map(int, match.groups()))
    need(max(result) < 2**64, "tail receipt overflow")
    return result


def stats(values):
    ordered = sorted(values)
    n = len(ordered)
    return dict(n=n, p50=median(ordered), p95=ordered[(95*n+99)//100-1], maximum=ordered[-1])


def round_metrics(row, source_set, packets, length, previous):
    calls = row["calls"]
    expected = [(pd, index*length) for pd in source_set for index in range(packets)]
    joined, verified = row["joined_ns"], row["verified_ns"]
    need([tuple(call[:2]) for call in calls] == expected and all(
         0 <= start < end <= joined <= verified for _, _, start, end in calls), "tail timing or packet inventory")
    need(row["before"] == previous and len(row["driver"]) == 2 and row["driver"] == row["derived"],
         "tail driver reconciliation or continuity")
    need(PIN.fullmatch(row["capture_sha256"]), "tail guard capture digest")
    lane_times = {pd: [(start, end) for source, _, start, end in calls if source == pd] for pd in (0, 1)}
    for pd in (0, 1):
        old_count, old_bytes = numbers(previous[pd])
        count, size = numbers(row["driver"][pd])
        lane = lane_times[pd]
        need((count-old_count, size-old_bytes) == (len(lane), len(lane)*length)
             and (lane or row["driver"][pd] == previous[pd]), "tail engine delta")
        need(all(end <= next_start for (_, end), (next_start, _) in zip(lane, lane[1:])), "tail lane order")
    api = max(call[3] for call in calls)-min(call[2] for call in calls)
    fields = dict(api_ns=api, dispatch_ns=joined, verified_ns=verified)
    if len(source_set) == 2:
        a, b = lane_times[0], lane_times[1]
        fields["overlap_ns"] = sum(max(0, min(end, other_end)-max(start, other_start))
                                   for start, end in a for other_start, other_end in b)
        fields["start_skew_ns"] = abs(a[0][0]-b[0][0])
    return fields, row["driver"]


def cases(data):
    rows = data["cases"]
    order = sorted({row["packets"] for row in rows})
    need(order in ([1], [1, 4, 16]), "tail packet experiment")
    shapes = [(size, direction, packets) for size in (65536, 131072)
              for direction in LANES for packets in order]
    expected = [(block, arm, mode, size, direction, packets)
                for block, spread in enumerate((shapes, reversed(shapes)))
                for size, direction, packets in spread
                for arm, mode in enumerate(BLOCKS[(block+shapes.index((size, direction, packets))) % 2])]
    need([(row["block"], row["arm"], row["mode"], row["bytes_per_direction"], row["flow"], row["packets"])
          for row in rows] == expected, "tail crossover case order")
    return rows


def replay(data):
    need(data["schema"] == "openxpu.flow16.tail.v1" and PIN.fullmatch(data["source_sha256"])
         and PIN.fullmatch(data["latency_worker_sha256"]), "tail evidence identity")
    duration, workload = phases(data["window"])
    previous = [ZERO, ZERO]
    rows = cases(data)
    measured = defaultdict(list)
    block_arms = defaultdict(list)
    rounds = count = captures = 0
    for case in rows:
        shape = case["bytes_per_direction"], case["flow"], case["packets"]
        size, flow, packets = shape
        mode = case["mode"]
        need(len(case["rounds"]) == 9, "tail case denominator")
        samples = []
        for entry in case["rounds"]:
            row, previous = round_metrics(entry, LANES[flow], packets, size//packets, previous)
            samples.append(row)
            rounds += 1
            count += len(entry["calls"])
            captures += 4*len(LANES[flow])
        measured[shape, mode].extend(samples[1:])
        block_arms[shape, case["block"]].append((mode, median(sample["api_ns"] for sample in samples[1:])))
    need(sum(numbers(row)[0] for row in previous) == count, "tail total driver completion count")
    results = []
    for shape in sorted({shape for shape, _ in measured}):
        arms = {}
        for mode in ("legacy", "short"):
            warm = measured[shape, mode]
            need(len(warm) == 32, "tail warm denominator")
            result = {field: stats([record[field] for record in warm]) for field in warm[0]}
            if shape[1] == "duplex":
                result["positive_overlap_rounds"] = sum(row["overlap_ns"] > 0 for row in warm)
            arms[mode] = result
        pairs = []
        for block in (0, 1):
            selected = block_arms[shape, block]
            for first, second in (selected[:2], selected[2:]):
                costs = dict((first, second))
                pairs.append(dict(block=block, order="AB" if first[0] == "legacy" else "BA",
                                  api_p50_saved_ns=costs["legacy"]-costs["short"]))
        results.append(dict(bytes_per_direction=shape[0], flow=shape[1], packets=shape[2],
                            arms=arms, pairs=pairs))
    return dict(cases=len(rows), rounds=rounds, confirmed_calls=count, guard_captures=captures,
                transaction_ns=duration, guarded_workload_ns=workload, shapes=results)


def self_test(evidence):
    path = ("cases", 0, "rounds", 0)
    controls = (
        (("window", "safe_to_unload"), False, "retirement"),
        (("cases", 0, "arm"), 1, "crossover"),
        (path + ("driver", 0), ZERO, "reconciliation"),
        (path + ("before", 0), "1 4096 cbf29ce484222325", "continuity"),
        (path + ("calls", 0, 3), 0, "timing"),
        (path + ("capture_sha256",), "", "capture"),
    )
    for keys, new_value, reason in controls:
        broken = deepcopy(evidence)
        obj = broken
        for key in keys[:-1]:
            obj = obj[key]
        obj[keys[-1]] = new_value
        try:
            replay(broken)
        except ValueError as exc:
            need(reason in str(exc), "tail control rejected outside its expected gate")
        else:
            raise ValueError(f"tail control accepted invalid {reason}")
    return len(controls)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("evidence", type=Path)
    cli.add_argument("--self-test", action="store_true")
    args = cli.parse_args()
    evidence = json.loads(args.evidence.read_bytes())
    result = replay(evidence)
    if args.self_test:
        result["negative_controls"] = self_test(evidence)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
