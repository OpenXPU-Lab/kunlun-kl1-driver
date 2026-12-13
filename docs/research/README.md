# Peer-copy measurements

Choose the study that matches the question. The [architecture guide](../architecture.md) explains the route and completion policies. The [reproduction protocol](../../REPRODUCE.md) describes the source, destination and guard checks.

| Question | Setup | Evidence |
|---|---|---|
| Did the [released patch](../../RELEASE.md) change the route? | One 8 MiB API call per direction and mode on December 12. Direct copies reached 15.95 GB/s from PD0 to PD1 and 13.34 GB/s in reverse. | [Call times and route checks](../../evidence/peer-20261212.csv) |
| How does polling affect small messages? | [SSE14](../../SSE14.md) compares completion policies. Replay the pilot to inspect API, dispatch and verification times separately. | [SSE15 pilot](../../evidence/sse15-pilot.json) |
| How do we attribute a strict transfer? | [Flow16](../../FLOW16.md) records per-engine completion and ordering. Inspect tail latency and overlap by direction and packet count. | [Tail study](../../evidence/flow16-tail.json) |

The separate [128 MiB per direction study](https://github.com/OpenXPU-Lab/.github/blob/main/research/k2rt-status.md#december-12-interconnect-observations) reports medians of three rounds per mode. For duplex, it counts the payload in both directions over a common wall-clock interval. Keep that denominator separate from the individual 8 MiB calls.

[CPU replay commands](../../README.md#start-with-the-right-environment) · [Installation and recovery](../install.md)
