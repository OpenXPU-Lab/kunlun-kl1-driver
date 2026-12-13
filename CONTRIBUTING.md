# Contributing · kunlun-kl1-driver

Start from main and include a focused reproducer with each change. Run the host check below from the repository root.

```sh
python3 -IB scripts/replay_flow16_tail.py evidence/flow16-tail.json --self-test
```

Follow [REPRODUCE.md](REPRODUCE.md) for hardware comparisons. Report the input revision, toolchain, actual execution path and timing interval. Include only redistributable fixtures and credit third-party code in [NOTICE](NOTICE).
