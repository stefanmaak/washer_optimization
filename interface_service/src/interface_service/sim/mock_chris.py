"""Mock of Chris' agents: sends random washing protocols to the interface service whenever a slot is free.

It talks to the service over HTTP like the real agents and never reads the results. It does watch the status of
its runs: when one fails, it stops sending tests and keeps the error (shown in the GUI) instead of refilling the
freed slot, which would only fail again while the setup has a problem.
"""

import logging
import random
import threading
import time

import httpx
from bluewasher_sila.hardware_comm.command_structure import program_to_str_list
from bluewasher_sila.hardware_comm.commands import Centrifugation, Dispense, Prime

logger = logging.getLogger(__name__)

MIN_RPM = 400
MAX_RPM = 3500
MIN_WASHES = 5
MAX_WASHES = 12


def random_protocol(rng: random.Random, max_rpm: int = MAX_RPM) -> str:
    """One washing round: optionally prime, then one dispense and 1-2 spins of at most max_rpm."""
    channel = rng.randint(0, 6)
    steps = []
    if rng.random() < 0.3:
        steps.append(Prime(channel=channel, volume=rng.choice([10, 20, 50])))
    steps.append(Dispense(channel=channel, volume=rng.randint(20, 100), pressure=rng.randint(1, 5)))
    for _ in range(rng.randint(1, 2)):
        steps.append(Centrifugation(
            duration_in_ms=rng.randint(1, 20) * 1000,
            rpm=rng.choice([-1, 1]) * rng.randrange(MIN_RPM, max_rpm + 1, 50),
            acceleration=rng.randrange(200, 1501, 100),
            deceleration=rng.randrange(200, 1001, 100),
        ))
    return "\n".join(program_to_str_list(steps))


def random_test(rng: random.Random, max_washes: int = MAX_WASHES, max_rpm: int = MAX_RPM) -> dict:
    n_washes = rng.randint(min(MIN_WASHES, max_washes), max_washes)
    coverage_checks = sorted(w for w in range(1, n_washes) if rng.random() < 0.3)
    return dict(protocol=random_protocol(rng, max_rpm), n_washes=n_washes, coverage_checks=coverage_checks)


class MockChris:
    def __init__(
        self,
        service_url: str,
        poll_interval: float = 0.25,
        seed: int | None = None,
        max_washes: int = MAX_WASHES,
        max_rpm: int = MAX_RPM,
    ):
        if max_rpm < MIN_RPM:
            raise ValueError(f"max_rpm must be at least {MIN_RPM}")
        self.service_url = service_url
        self.poll_interval = poll_interval
        self.max_washes = max_washes
        self.max_rpm = max_rpm
        self.rng = random.Random(seed)
        self.submitted = 0
        self.error: str | None = None
        """Why mock Chris stopped by itself (a run failed). Cleared when it is started again."""
        self._pending: set[str] = set()
        """Submitted runs that have not ended yet."""
        self._exit_on_stop = False
        self._running = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._running.is_set()

    def set_running(self, running: bool) -> None:
        if running:
            self.error = None
            self._running.set()
            if self._thread is None:
                self._thread = threading.Thread(target=self._loop, name="mock-chris", daemon=True)
                self._thread.start()
        else:
            self._running.clear()

    def run_forever(self) -> None:
        """Sends tests until a run fails."""
        self._exit_on_stop = True
        self._running.set()
        self._loop()

    def _loop(self) -> None:
        with httpx.Client(base_url=self.service_url, timeout=10) as http:
            while True:
                if self._exit_on_stop and not self.running:
                    return
                self._running.wait()
                try:
                    self._check_runs(http)
                    if self.running:
                        self._submit_while_free(http)
                except httpx.HTTPError as e:
                    logger.warning("interface service not reachable: %s", e)
                time.sleep(self.poll_interval)

    def _check_runs(self, http: httpx.Client) -> None:
        """Forgets ended runs; stops at the first failed one."""
        for run_id in sorted(self._pending):
            response = http.get(f"/tests/{run_id}")
            response.raise_for_status()
            info = response.json()
            if info["status"] in ("finished", "failed"):
                self._pending.discard(run_id)
            if info["status"] == "failed":
                self.error = f"run {run_id} failed: {info.get('error')}"
                self._running.clear()
                logger.error("mock Chris stopped, %s", self.error)
                return

    def _submit_while_free(self, http: httpx.Client) -> None:
        response = http.get("/capacity")
        response.raise_for_status()
        for _ in range(response.json()["free"]):
            if not self.running:
                return
            test = random_test(self.rng, self.max_washes, self.max_rpm)
            response = http.post("/tests", json=test)
            response.raise_for_status()
            self.submitted += 1
            self._pending.add(response.json()["run_id"])
            logger.info(
                "mock Chris submitted %s: %d washes, coverage checks %s",
                response.json()["run_id"], test["n_washes"], test["coverage_checks"],
            )
