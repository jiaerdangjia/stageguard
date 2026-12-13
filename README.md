# Stageguard

Can a ten-minute render finish before the backup starts?

Stageguard checks a job against a host snapshot and protected time windows. It reports **every** reason to defer. Use it before rendering, local inference, or a long test suite on a shared machine.

## Try it

Python 3.10+ with the standard library. Download the repository or run the following commands.

```sh
git clone https://github.com/jiaerdangjia/stageguard.git
cd stageguard
python3 -B stageguard.py examples/render.json --now 1700000000
python3 -B stageguard.py examples/render.json --now 1700000041
```

The first check allows the render. Start 41 seconds later and the 600-second render plus its 60-second safety buffer would overlap the backup by one second. The second command returns exit code 1.

```json
{"decision": "defer", "protected_until": 1700000701, "reasons": ["protected_window"], "sample_age_s": 41}
```

## Use your own measurements

Copy [the synthetic snapshot](examples/render.json). Replace every field with measurements and estimates for the same host. For live use omit `--now`. Pipe JSON to `python3 stageguard.py -` or import `decide(snapshot, now)`.

- **job** — expected duration in seconds, peak extra RAM and disk space in MiB, and whether a GPU is required.
- **host** — Unix time of measurement, available RAM and disk, nonnegative swap growth over your sampling interval, GPU utilization from 0 through 100 and a boolean busy flag. Unknown numeric resource samples use JSON null. A required unknown resource defers work.
- **policy** — maximum sample age, RAM and disk floors to preserve, inclusive swap and GPU ceilings, and time buffer. Use the same swap interval in policy calibration and collection.
- **windows** — absolute Unix seconds, start inclusive and end exclusive. Expand recurring local times in the caller. Include all upcoming windows across the job horizon.

Integer inputs and the buffered end time must fit in the nonnegative range of a signed 64-bit integer.

Use only exit **0** to proceed. **1** means defer, **2** means invalid input. Treat other failures as unavailable. Recheck inside the caller's lock immediately before launch. Never run jobs based on a replay timestamp.

## Architecture and limitations

One bounded JSON input → strict schema and freshness checks → interval and capacity comparisons → one JSON decision. The CLI accepts at most 64 KiB. It performs no system probes, network requests, scheduling or process execution. The caller owns atomic resource reservations and measurement integrity. Concurrent callers can both see the same free memory. Long-running work can still overrun its estimate.

See [contribution and security guidance](CONTRIBUTING.md). MIT licensed. Runtime dependencies are limited to Python's standard library. CI references GitHub's MIT-licensed actions/checkout by commit, without vendoring it.

## Release notes

0.1.0 — initial standalone preflight, deterministic replay, synthetic render example and regression tests. Next priority is real feedback on missing measurements and actionable deferral messages.
