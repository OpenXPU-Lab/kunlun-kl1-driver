#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Recompute the Direct-only ABBA pilot from de-identified interval evidence."""

from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median


SCHEMA = "openxpu.sse15.pilot.v1"
FLOWS = {"01": (0,), "10": (1,), "duplex": (0, 1)}
ARMS = ("legacy", "short")
SIZES = (65536, 131072)
RECOVERY = ("prepared", "remove_stock", "insert_candidate", "candidate_ready", "trial",
            "drained", "remove_candidate", "restore_stock", "stock_ready", "stock_verified")
ACK = re.compile(r"kunlun: \[INFO\] \[xpu_(\d+)\] P2P direct ok "
                 r"src=(0x[\da-f]+) dst=(0x[\da-f]+) sz=(0x[\da-f]+) cycles=(\d+)")


def check(valid, message):
    if not valid:
        raise ValueError(message)


def select(events, kind, count):
    records = [event for event in events if event["event"] == kind]
    check(len(records) == count, "event inventory")
    return records


def deidentify(raw):
    """Verify the private receipt before projecting only timing, shape, and counts."""
    receipt = json.loads(raw)
    trial = receipt["test"]
    check(receipt["passed"] and receipt["switch"] and trial["passed"] and trial["safe_to_unload"]
          and tuple(name for name, _ in receipt["events"]) == RECOVERY
          and all(record[1] == 0 for record in receipt["module_commands"]), "controller retirement")
    before, after = receipt["before"], receipt["after"]
    check(all(before[k] == after[k] for k in ("boot_id", "driver_srcversion", "pci", "services", "p2p_stub"))
          and before["driver_srcversion"] != trial["candidate"]["srcversion"], "stock restored")
    check(all(dev["state"] == "RUNNING" and dev["error"] == "no error" and not dev["sessions"]
              and dev["hbm_pages"] == 0 and dev["resets"] == 0
              for snap in (before, after) for dev in snap["devices"].values()), "idle device recovery")
    check(len(trial["cases"]) == 48, "case count")
    cases = []
    for c in trial["cases"]:
        size, flow = c["total"], c["flow"]
        lanes = FLOWS[flow]
        check(c["passed"] and not c["retained"] and c["rc"] == 0 and c["route"] == "direct"
              and c["rounds"] == 9 and c["packets"] == 1 and c["packet"] == size, "case status")
        expected_acks = []
        for ack in c["sse"]:
            match = ACK.fullmatch(ack["raw"])
            check(match is not None, "invalid Direct receipt")
            pd, src, dst, length, ticks = match.groups()
            check(int(ticks) == ack["host_poll_cycles"] > 0, "ACK counter")
            expected_acks.append((int(pd), int(src, 16), int(dst, 16), int(length, 16), int(ticks)))

        captures = {}
        rounds = []
        for j in range(9):
            items = [ev for ev in c["events"] if ev.get("round") == j]
            dispatch, = select(items, "latency_return", 1)
            checked, = select(items, "latency_verified", 1)
            copies = select(items, "latency_call", len(lanes))
            check(tuple(sorted(ev["source_pd"] for ev in copies)) == lanes, "copy direction")
            base = dispatch["dispatch_ns"]
            intervals = []
            round_acks = expected_acks[:len(lanes)]
            del expected_acks[:len(lanes)]
            for ev in sorted(copies, key=lambda entry: entry["source_pd"]):
                pd = ev["source_pd"]
                check(ev["offset"] == 0 and ev["destination_pd"] == 1-pd and ev["bytes"] == size
                      and ev["owner"] == dispatch["owner"] == checked["owner"]
                      and ev["generation"] == dispatch["generation"] == checked["generation"], "owned transfer")
                target = (pd, int(ev["source_addr"], 16), int(ev["destination_addr"], 16), size)
                matching = [a for a in round_acks if a[:4] == target]
                check(len(matching) == 1, "unique matching ACK")
                round_acks.remove(matching[0])
                intervals.append([pd, ev["start_ns"]-base, ev["end_ns"]-base, matching[0][-1]])
                paths = [f"round-{j}/pd{pd}/{name}.bin" for name in
                         ("source-in", "source-out", "destination-in", "destination-out")]
                digests = [c["raw"][path] for path in paths]
                check(digests[0] == digests[1] and digests[2] != digests[3]
                      and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in digests), "capture digest inventory")
                captures.update(zip(paths, digests))
            joined, verified = dispatch["joined_ns"]-base, checked["completed_ns"]-base
            check(min(x[1] for x in intervals)+base == dispatch["first_ns"]
                  and max(x[2] for x in intervals)+base == dispatch["last_ns"], "observed API extent")
            rounds.append(dict(joined_ns=joined, verified_ns=verified, calls=intervals))
            metrics = c["round_metrics"][j]
            check(metrics["api_shared_ns"] == dispatch["last_ns"]-dispatch["first_ns"]
                  and metrics["dispatch_shared_ns"] == joined and metrics["verified_ns"] == verified,
                  "independent controller timers")
        check(not expected_acks and captures == c["raw"], "exhaustive ACK and capture review")
        cases.append(dict(block=c["block"], arm=c["arm"], bytes_per_direction=size, flow=flow,
                          mode=c["mode"], rounds=rounds))
    check(trial["kernel_log_sequence"][1] - trial["kernel_log_sequence"][0] + 1 == 576,
          "contiguous Direct ACK window")
    return dict(schema=SCHEMA, private_receipt_sha256=sha256(raw).hexdigest(),
                candidate=trial["candidate"], stock_srcversion=after["driver_srcversion"],
                xre_sha256=receipt["worker"]["libxpurt.so.1"],
                worker_sha256=receipt["worker"]["latency10"], kernel=before["kernel"],
                hardware="one KL1 K200 with two PDs", direct=1, cold_rounds_per_case=1,
                guard_captures=2304, stock_recovery_verified=True, cases=cases)


def describe(values):
    ordered = sorted(values)
    return dict(n=len(values), p50=median(ordered), p95=ordered[(95*len(ordered)+99)//100-1],
                maximum=ordered[-1])


def summary(data):
    check(data["schema"] == SCHEMA and data["direct"] == 1
          and data["stock_recovery_verified"] is True and data["cold_rounds_per_case"] == 1,
          "dataset preconditions")
    measurements, shapes, paired = defaultdict(list), defaultdict(list), defaultdict(list)
    total_rounds = total_acks = 0
    for case in data["cases"]:
        size, flow, mode, block = (case[k] for k in ("bytes_per_direction", "flow", "mode", "block"))
        check(size in SIZES and flow in FLOWS and mode in ARMS and block in (0, 1)
              and len(case["rounds"]) == 9, "case bounds")
        lanes = FLOWS[flow]
        shape = (size, flow)
        warm = []
        for j, sample in enumerate(case["rounds"]):
            calls = sample["calls"]
            check(tuple(call[0] for call in calls) == lanes, "direction inventory")
            joined, verified = sample["joined_ns"], sample["verified_ns"]
            check(all(0 <= start < end <= joined <= verified and ticks > 0 for _, start, end, ticks in calls),
                  "invalid timing boundary")
            total_rounds += 1
            total_acks += len(calls)
            if j == 0:
                continue
            api = max(c[2] for c in calls) - min(c[1] for c in calls)
            overlap, skew = 0, 0
            if len(calls) == 2:
                a, b = calls
                overlap = max(0, min(a[2], b[2])-max(a[1], b[1]))
                skew = abs(a[1]-b[1])
            warm.append((api, joined, verified, overlap, skew, [c[3] for c in calls]))
        measurements[shape, mode].extend(warm)
        shapes[shape, block].append((case["arm"], mode, median(r[0] for r in warm)))
    for (shape, block), cases in shapes.items():
        modes = [m for _, m, _ in cases]
        check([index for index, _, _ in cases] == list(range(4))
              and modes in (["legacy", "short", "short", "legacy"], ["short", "legacy", "legacy", "short"]),
              "out-of-order crossover arm")
        for pair in (cases[:2], cases[2:]):
            first, second = pair
            treatment = {first[1]: first[2], second[1]: second[2]}
            paired[shape].append(dict(block=block, order="AB" if first[1] == "legacy" else "BA",
                                      api_p50_saved_ns=treatment["legacy"]-treatment["short"]))
    reports = []
    for size in SIZES:
        for flow in FLOWS:
            shape = size, flow
            check(len(shapes[shape, 0]) == len(shapes[shape, 1]) == 4
                  and shapes[shape, 0][0][1] != shapes[shape, 1][0][1], "unbalanced crossover")
            arms = {}
            for mode in ARMS:
                values = measurements[shape, mode]
                check(len(values) == 32, "warm denominator")
                fields = ("api_ns", "dispatch_ns", "verified_ns", "overlap_ns", "start_skew_ns")
                stats = {field: describe([r[i] for r in values])
                         for i, field in enumerate(fields) if i < 3 or flow == "duplex"}
                stats["poll_ticks"] = describe([t for r in values for t in r[5]])
                if flow == "duplex":
                    stats["overlap_rounds"] = sum(r[3] > 0 for r in values)
                arms[mode] = stats
            reports.append(dict(bytes_per_direction=size, flow=flow, arms=arms, case_pairs=paired[shape]))
    check((len(data["cases"]), total_rounds, total_acks, data["guard_captures"]) == (48, 432, 576, 2304),
          "full run denominator")
    return dict(cases=48, rounds=total_rounds, direct_acks=total_acks,
                guard_captures=data["guard_captures"], stock_recovery_verified=True, shapes=reports)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("evidence", type=Path)
    cli.add_argument("--project-private-receipt", type=Path, metavar="NEW_JSON",
                     help="validate a local controller receipt and write the allowlisted public fields")
    args = cli.parse_args()
    raw = args.evidence.read_bytes()
    data = deidentify(raw) if args.project_private_receipt else json.loads(raw)
    value = summary(data)
    if args.project_private_receipt:
        with args.project_private_receipt.open("x", encoding="utf-8", newline="\n") as dst:
            json.dump(data, dst, separators=(",", ":"))
            dst.write("\n")
    print(json.dumps(value, indent=2))


if __name__ == "__main__":
    main()
