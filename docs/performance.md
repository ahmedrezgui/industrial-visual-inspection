# CPU inference measurements

[Run record and artifact hashes](results/cpu-v1.json) · [Benchmark code](../src/industrial_inspection/benchmark.py)

After fitting [both detectors](patchcore.md), use the same audited dataset and run

```sh
uv run --locked --extra patchcore inspect-benchmark --baseline artifacts/spatial-v1 --patch artifacts/patch-v1 --output reports/generated/cpu-v1.json
```

## Protocol

Windows 11, Intel Core i7-11370H, Python 3.12.8, PyTorch 2.10.0+cpu, two Torch and BLAS threads. Each detector scores one preprocessed 256 × 256 RGB frame at a time. Timings include patch extraction, neighbor search, smoothing and aggregation where applicable. They exclude file I/O, decoding, resizing, serialization, HTTP and persistence. Avoid treating these as service response times.

After five warm-ups per detector, rotate execution order over three passes through the entire normal validation split. Use wall time from a monotonic high-resolution timer. Report pooled median and 95th percentile, and divide the total frame count by the sum of elapsed times for serial throughput. Each repeated pass reuses the same inputs. Desktop load, thermal throttling and threading affect results.

## Results

| Product | Method | Median ms | p95 ms | Images/s |
| --- | --- | ---: | ---: | ---: |
| Bottle | RGB | 1.94 | 2.91 | 481.46 |
| Bottle | PatchCore | 78.76 | 116.04 | 12.28 |
| Bottle | Channels-last | 68.72 | 100.70 | 14.07 |
| Grid | RGB | 1.90 | 2.82 | 478.57 |
| Grid | PatchCore | 78.71 | 117.86 | 12.14 |
| Grid | Channels-last | 64.40 | 102.20 | 14.62 |

At revision `b8cdab9`, 42 bottle and 53 grid validation images yielded 126 and 159 observations per method respectively. Sampled maximum process RSS was 413 MiB for bottle and 425 MiB for grid. This includes the input cache, Python, both backbones and both detector types. Sampling after each group can miss transient allocations. The [JSON](results/cpu-v1.json) records exact model sizes separately.

## Optimization decision

Changing the convolution weight layout to channels-last can improve memory access without retraining. Relative to the original layout, the largest absolute image-score differences were 4.54 × 10⁻⁷ or less. The largest map difference was 9.14 × 10⁻⁵ or less. Across a paired pass there were zero changed image decisions, one changed bottle mask pixel and zero changed grid mask pixels. This is close numerical agreement on normal images. Defective-image equivalence remains unverified. The API retains the evaluated layout.

An ONNX export of the extractor alone would leave exact neighbor search, SciPy smoothing, aggregation and thresholding in the host process. The current implementation crosses PyTorch, NumPy and Pillow boundaries. Full export needs equivalent tensor operators and parity checks on boundary cases. No ONNX acceleration or hardware-independent throughput is claimed.

The API emits inspection timing logs and has a health endpoint. Use these with the history view for local diagnosis. The application does not run an external metrics service.
