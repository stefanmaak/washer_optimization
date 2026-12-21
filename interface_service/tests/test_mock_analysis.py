import asyncio
from types import SimpleNamespace

from interface_service.config import Settings
from interface_service.models import TestRequest
from interface_service.sim.mock_analysis import MockAnalysis, MockAnalysisBackend
from interface_service.sim.mock_chris import random_protocol
from interface_service.sim.settings import WashModelParameters
from test_platform_backend import FakeOrchestratorService


def request(n_washes: int = 4, checks: list[int] | None = None) -> TestRequest:
    import random

    protocol = random_protocol(random.Random(0), max_rpm=2000)
    return TestRequest(protocol=protocol, n_washes=n_washes, coverage_checks=checks or [2])


def test_measurements_follow_the_process():
    analysis = MockAnalysis(WashModelParameters(), seed=0)
    run = analysis.evaluate_run("r1", request())
    assert [w for w, _ in run.coverage_points] == [0, 2, 4]
    assert run.coverage_points[0][1] == 100.0
    assert all(a[1] > b[1] for a, b in zip(run.coverage_points, run.coverage_points[1:]))
    assert [w for w, _ in run.non_empty_wells] == [1, 2, 3, 4]
    assert analysis.version == 1
    assert analysis.runs_snapshot()[0].number == 1


def test_backend_evaluates_after_the_process_finished(tmp_path):
    service = FakeOrchestratorService(["Idle", "Running", "Finished"])
    analysis = MockAnalysis(WashModelParameters(), seed=0)
    backend = MockAnalysisBackend(Settings(data_dir=tmp_path, status_poll_interval=0.0), analysis)
    backend._orchestrator = SimpleNamespace(LabOrchestratorService=service)
    backend._save_protocol = lambda name, lines: None
    out_dir = tmp_path / "images" / "run1"
    out_dir.mkdir(parents=True)

    assert asyncio.run(backend.execute("run1", request(), out_dir)) == []
    assert service.started == []
    assert [r.process_name for r in analysis.runs] == ["run1"]
    assert analysis.active_runs == 0
