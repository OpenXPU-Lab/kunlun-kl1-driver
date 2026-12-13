# Flow16 strict SSE completion receipts

Flow16 adds an experimental strict route for one pair of KL1 physical domains on the same card. The module option `kl1_p2p_strict16` is read-only once loaded and defaults to off. In a strict window, the peer ioctl accepts aligned transfers from 4 KiB through 128 KiB with ordinary Direct enabled and the stub disabled. An unqualified transfer returns an error before dispatch. The strict handler returns DMA errors to the caller, and the existing timeout and unexpected-counter latch holds the engine. This mode keeps the qualified SSE wait algorithm.

## Completion ownership

Each source-domain SSE engine has an independent receipt. Its existing mutex covers the attempt counter, dispatch, observation of exactly one completion, and the update to the successful count, cumulative bytes, and ordered extent fingerprint. An attempt with no successful completion prevents another peer command on that engine. The success receipt mixes the completed ordinal, source address, destination address and byte count using unsigned 64-bit arithmetic. The fingerprint is a compact route-integrity check within an exclusive window.

An administrator can read `sse_peer16` under the existing proc directory for each KL1 PD. Each line contains the format and version, PD, strict flag, uncertain-completion flag, attempts, completions, bytes and the hexadecimal fingerprint. A snapshot takes the engine lock without waiting on an in-flight command. A busy, inconsistent, or faulted engine blocks batch acceptance. The kernel emits the older per-copy success log only in legacy mode.

The pinned XRE 4.33.0 binary with SHA-256 `9eb81f80bf6be8c9d003afe27c4ecefa6aa50db4c92b0d3f9f2973dd721c09a0` was checked offline. Its two peer dispatch branches each issue one peer ioctl. The KL1 handler routes both selectors through the same strict gate. The checked XRE propagates ioctl errors to its caller. Requalify the actual SDK dispatch when the SDK identity changes.

The runtime must verify the exact loaded module, hold both hardware locks and retain the source and destination owners. A successful SDK return can release the copy dependency inside the graph. The controller accepts a graph result only after both root-read receipts agree with the exact sequence independently computed by the provider. An uncertain operation retains the owners and locks. Safe restoration requires a verified idle state and positive retirement of every issued batch. The separately reviewed stock module and startup settings are used at recovery.

## Authorized source rebuild

Flow16 uses the same independently authorized post-overlay 4.33.0 input as [SSE14](SSE14.md). The predecessor source archive digest is `c38d53278ad3a6354da1a059e574cb211e09a79ff7836c045229efe2f4c01e43`. The Flow16 generator modifies five digest-pinned predecessor files and adds the authored receipt header. The authorized source and build outputs stay in the authorized build environment. [Licensing and provenance](NOTICE)

```sh
python3 -B scripts/prepare_flow16.py "$AUTHORIZED_STOCK_ARCHIVE" --output "$PRIVATE_DIR/flow16.tar.gz"
tar -xf "$PRIVATE_DIR/flow16.tar.gz" -C "$PRIVATE_DIR"
make -C "$PRIVATE_DIR/source/kunlun_module" -j4 \
  CC=x86_64-linux-gnu-gcc-12 KERNELDIR=/usr/src/linux-headers-6.8.0-138-generic \
  NV_KERNEL_MODULES=kunlun modules
```

The reconstructed source tar has SHA-256 `5a48eedcb84645a395ddf83b21621960884376f07cbdae872f46b22794f5be6a`. The offline GCC 12.3 / Ubuntu 6.8.0-138-generic build produced SHA-256 `6ca78011300b85c881a1a623ff96fb546d6c43d50ad62609c963680c7bf71171`, GNU build ID `e9f4f4cd75387766a9eee4ae5a801d81116bef7f` and srcversion `1F175B6CB4A9F1FF372B302`. Record the identity of each rebuilt module before a hardware trial.

The GitHub Actions job runs the public timing replay, C receipt concurrency and failure controls, and the source-generator entry points on a CPU runner. An authorized local driver source is needed to repeat the kernel build.

```sh
python3 -B scripts/check_flow16_private.py "$AUTHORIZED_STOCK_ARCHIVE"
```

This additional CPU fixture tests the exact generated ioctl and lock wrapper against a device-memory double. It verifies legacy staging, strict refusal of invalid routes, failure propagation, result delivery errors and the held-engine state.

## Strict Direct tail-latency crossover

One KL1 K200 ran 48 Direct-only cases in two counterbalanced blocks, holding the same strict module and SDK for both polling modes. The 432 rounds completed 576 peer copies, 2,304 guarded source/destination captures and verified stock restoration. The table reports the host API interval from the earliest peer-call entry to the latest return in each round. Each cell includes all 32 warm samples for that shape and polling mode. The first round of each case is included in completion and guard checks and excluded from the predeclared warm timing statistic.

| Bytes per direction | Source direction | Normal polling p50 / p95 / max, µs | Short polling p50 / p95 / max, µs |
| ---: | --- | ---: | ---: |
| 64 KiB | PD0 → PD1 | 661.60 / 1011.23 / 1020.06 | 6.07 / 7.11 / 7.17 |
| 64 KiB | PD1 → PD0 | 816.76 / 1036.40 / 1042.52 | 5.95 / 7.35 / 7.54 |
| 64 KiB | Duplex | 728.36 / 996.00 / 1076.43 | 41.74 / 88.77 / 88.94 |
| 128 KiB | PD0 → PD1 | 625.81 / 1016.40 / 1034.06 | 7.03 / 7.38 / 7.40 |
| 128 KiB | PD1 → PD0 | 664.65 / 1015.53 / 1042.30 | 7.06 / 7.34 / 12.07 |
| 128 KiB | Duplex | 570.63 / 1026.56 / 1044.84 | 34.37 / 63.87 / 90.74 |

Short polling lowered the API median in all 24 adjacent pairs. The separate dispatch-to-verification median remained around 55 ms in both arms. The two host API intervals overlapped in 32/32 normal rounds at each duplex size and in 8/32 and 7/32 short-poll rounds respectively. These intervals measure host-call concurrency. Per-engine receipts and guarded data verify both directions, while device execution overlap would require a device-side timing source. This comparison covers one packet per direction at 64 and 128 KiB.

The offline replay checks the complete transaction and both engine sequences. The private review used the raw owner and extent tuples to recompute all receipt fingerprints, and regenerated every payload and guard capture hash independently from the fixture. The public archive preserves relative API timestamps, expected and observed receipt words, and the capture-set digests. [Tail-latency evidence](evidence/flow16-tail.json)

```sh
python3 -IB scripts/replay_flow16_tail.py evidence/flow16-tail.json --self-test
```
