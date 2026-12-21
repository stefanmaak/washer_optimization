# Washing interface service

HTTP service that accepts BlueWasher protocol tests, turns each into a pythonLab process and runs it on cage2.
The API is documented at `http://<host>:8100/docs` while the service runs.

## Installation

```bash
pip install -e ".[platform]"   # real cage2 (needs sila2)
pip install -e ".[sim]"        # simulated cage2 with GUI
pip install -e ".[dev]"        # tests
```

## Starting

### Real cage2

```bash
washing_interface_service --max-washes 8
```

By default the service connects to the orchestrator's SiLA server at `10.10.0.110:50099`. It only adds the
processes to the orchestrator, and you start them by hand in the orchestrator GUI. Pass `--start-processes` to have
the service start them.

The service saves each protocol on the BlueWasher's SiLA server, which it finds by SiLA discovery. To connect
directly instead, e.g. from another PC, pass `--bluewasher-address 10.10.0.110:50054`.

The service sends each generated process to the orchestrator as source code (SiLA command `LoadProcessSource`), so
it can run on any PC that reaches the orchestrator. The orchestrator needs a laborchestrator version with that command
(and its `NamePrefix` parameter): the processes appear there as WashOptimization1, WashOptimization2, ...
The generated processes only import pythonLab, so nothing of this package has to be installed there. A copy of each
process is kept locally in `<data-dir>/images/<run_id>/process.py`.

### Real cage2 with mock analysis

```bash
washing_interface_service --max-washes 8 --mock-analysis
```

Like above, the tests run on the real orchestrator and BlueWasher. In addition, a GUI on port 8050 (`--gui-port`)
has a Start/Stop button for mock Chris, which sends random protocols whenever a slot is free. Once a process has
finished, the wash model computes what the squids would have measured and the GUI plots it. Mock Chris stays within
`--max-washes` and spins at most 2000 rpm (`--mock-chris-max-rpm`). When a run fails, mock Chris stops instead of
sending a new test and the GUI shows the error in red; press Start to continue. There is no Gantt chart: the
orchestrator's GUI shows the execution.

### Simulated cage2

```bash
washing_interface_service --sim
```

Starts a simulated cage2 with a GUI on port 8050 (`--gui-port`). `--seed` fixes the simulated wash results and the
built-in mock client.

## Options

| Option                    | Default             | Meaning                                                            |
| ------------------------- | ------------------- | ------------------------------------------------------------------ |
| `--host`                  | `0.0.0.0`           | Address the HTTP API listens on                                    |
| `--port`                  | `8100`              | Port of the HTTP API                                               |
| `--data-dir`              | `./service_data`    | SQLite database, generated processes and images                    |
| `--max-parallel`          | `3`                 | Number of tests running at the same time                           |
| `--max-washes`            | no limit            | Largest `n_washes` accepted (larger requests are rejected with 422) |
| `--bluewasher-address`    | discovery           | `host:port` of the BlueWasher SiLA server                          |
| `--orchestrator-host`     | `10.10.0.110`       | Address of the orchestrator's SiLA server                          |
| `--orchestrator-port`     | `50099`             | Port of the orchestrator's SiLA server                             |
| `--start-processes`       | off                 | Start the added processes instead of only adding them              |
| `--mock-analysis`         | off                 | Real cage2 with wash-model measurements and mock Chris GUI         |
| `--mock-chris-max-rpm`    | 2000 / 3500         | Highest rotor speed of mock Chris (`--mock-analysis` / `--sim`)    |
| `--sim`                   | off                 | Run on the simulated cage2                                         |
| `--gui-port`              | `8050`              | Port of the GUI (`--sim`, `--mock-analysis`)                       |
| `--seed`                  | random              | Seed of the wash model and mock Chris                              |

## Examples

```bash
python examples/client.py --url http://localhost:8100       # submits a test and waits for its result
python examples/mock_chris.py --url http://localhost:8100   # sends random protocols whenever a slot is free
```

`client.py` is meant for the simulation: it sends a placeholder protocol with 12 washes, which a service started
with `--max-washes 8` rejects. `mock_chris.py` takes `--max-washes` and `--max-rpm` (default 2000).

## Tests

```bash
pytest
```

## Current limitations

- On the real cage2, coverage images are not collected yet: finished runs return an empty image list.
