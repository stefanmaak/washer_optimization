"""PlatformBackend against a fake orchestrator SiLA client."""

import asyncio
from types import SimpleNamespace

import pytest

from interface_service.backend import PlatformBackend
from interface_service.config import Settings


class FakeOrchestratorService:
    def __init__(self, statuses: list[str], load_error: Exception | None = None):
        self.statuses = list(statuses)
        self.load_error = load_error
        self.loaded: list[str] = []
        self.started: list[str] = []

    def LoadProcessSource(self, Source, NamePrefix):
        if self.load_error is not None:
            raise self.load_error
        self.loaded.append(Source)
        return SimpleNamespace(Name=f"{NamePrefix}1")

    def StartProcess(self, ProcessName):
        self.started.append(ProcessName)

    def GetStatus(self, ProcessName):
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        return SimpleNamespace(ProcessStatus=status)


def make_backend(tmp_path, service: FakeOrchestratorService, **kwargs) -> PlatformBackend:
    settings = Settings(data_dir=tmp_path, status_poll_interval=0.0, **kwargs)
    backend = PlatformBackend(settings)
    backend._orchestrator = SimpleNamespace(LabOrchestratorService=service)
    return backend


def process_file(tmp_path):
    out_dir = tmp_path / "images" / "run1"
    out_dir.mkdir(parents=True)
    (out_dir / "process.py").write_text("")
    return out_dir


def test_adds_without_starting_and_waits_for_finish(tmp_path):
    service = FakeOrchestratorService(["Idle", "Idle", "Running", "Finished"])
    backend = make_backend(tmp_path, service)
    out_dir = process_file(tmp_path)

    assert asyncio.run(backend._execute_process("class P: pass\n", out_dir)) == []
    assert service.loaded == ["class P: pass\n"]
    assert service.started == []
    assert service.statuses == ["Finished"]


def test_starts_when_configured(tmp_path):
    service = FakeOrchestratorService(["Finished"])
    backend = make_backend(tmp_path, service, start_processes=True)
    asyncio.run(backend._execute_process("", process_file(tmp_path)))
    assert service.started == ["WashOptimization1"]


def test_load_failure(tmp_path):
    error = RuntimeError("InvalidProcess: No subclass of PLProcess found")
    backend = make_backend(tmp_path, FakeOrchestratorService(["Finished"], load_error=error))
    with pytest.raises(RuntimeError, match="No subclass of PLProcess"):
        asyncio.run(backend._execute_process("", process_file(tmp_path)))


def test_orchestrator_without_load_process_source(tmp_path):
    backend = make_backend(tmp_path, FakeOrchestratorService(["Finished"]))
    backend._orchestrator = SimpleNamespace(LabOrchestratorService=SimpleNamespace())
    with pytest.raises(RuntimeError, match="no LoadProcessSource"):
        asyncio.run(backend._execute_process("", process_file(tmp_path)))


@pytest.mark.parametrize(
    "address, expected", [("10.10.0.110:50054", ("10.10.0.110", 50054)), ("localhost:1", ("localhost", 1))]
)
def test_parse_address(address, expected):
    from interface_service.backend import parse_address

    assert parse_address(address) == expected


@pytest.mark.parametrize("address", ["10.10.0.110", ":50054", "host:port"])
def test_parse_address_invalid(address):
    from interface_service.backend import parse_address

    with pytest.raises(ValueError):
        parse_address(address)
