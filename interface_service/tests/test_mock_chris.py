import random

from interface_service.backend import protocol_lines
from interface_service.models import TestRequest
from interface_service.sim.mock_chris import random_test
from interface_service.sim.settings import WashModelParameters
from interface_service.sim.wash_model import evaluate


def test_random_tests_are_valid_requests_and_spin_the_rotor():
    rng = random.Random(0)
    for _ in range(50):
        test = random_test(rng)
        request = TestRequest(**test)
        assert 5 <= request.n_washes <= 12
        lines = protocol_lines(request.protocol)
        assert any(line.startswith("rotormoveendless") for line in lines)
        assert evaluate(lines, WashModelParameters(), rng).loss >= 2.0


def test_limits():
    rng = random.Random(1)
    for _ in range(50):
        test = random_test(rng, max_washes=8, max_rpm=2000)
        assert 5 <= test["n_washes"] <= 8
        for line in protocol_lines(test["protocol"]):
            if line.startswith("rotormoveendless"):
                assert abs(int(line.split()[1])) <= 2000


class FakeResponse:
    def __init__(self, data: dict):
        self.data = data

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return self.data


class FakeService:
    """Two free slots; runs end with the status given per run id."""

    def __init__(self, outcomes: dict[str, str]):
        self.outcomes = outcomes
        self.posted = 0

    def get(self, path: str) -> FakeResponse:
        if path == "/capacity":
            return FakeResponse({"free": 2})
        run_id = path.rsplit("/", 1)[1]
        status = self.outcomes.get(run_id, "running")
        return FakeResponse({"status": status, "error": "RuntimeError('no BlueWasher')" if status == "failed" else None})

    def post(self, path: str, json: dict) -> FakeResponse:
        self.posted += 1
        return FakeResponse({"run_id": f"r{self.posted}"})


def test_stops_and_keeps_the_error_when_a_run_fails():
    from interface_service.sim.mock_chris import MockChris

    chris = MockChris("http://unused", seed=0)
    chris._running.set()
    service = FakeService({"r2": "failed"})

    chris._submit_while_free(service)
    assert service.posted == 2
    chris._check_runs(service)
    assert not chris.running
    assert chris.error == "run r2 failed: RuntimeError('no BlueWasher')"
    chris._submit_while_free(service)  # stopped: nothing more is sent
    assert service.posted == 2

    chris._running.clear()
    chris.set_running(True)  # starting again clears the error (the thread is not needed here)
    assert chris.error is None
    chris.set_running(False)


def test_finished_runs_are_forgotten():
    from interface_service.sim.mock_chris import MockChris

    chris = MockChris("http://unused", seed=0)
    chris._running.set()
    service = FakeService({"r1": "finished", "r2": "finished"})
    chris._submit_while_free(service)
    chris._check_runs(service)
    assert chris.running and chris.error is None and chris._pending == set()
