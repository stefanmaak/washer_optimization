"""Mock analysis for tests on the real cage2: the processes run on the real orchestrator, and once one has finished,
the wash model computes what the squids would have measured.

The measurements follow the generated process like in the simulation: a coverage check before the first wash, an
empty check after every wash and a coverage check after each wash in coverage_checks.
"""

import logging
import random
import threading
from pathlib import Path

from interface_service.backend import PlatformBackend, protocol_lines
from interface_service.config import Settings
from interface_service.models import TestRequest
from interface_service.sim.lab import SimRun
from interface_service.sim.settings import WashModelParameters
from interface_service.sim.wash_model import evaluate

logger = logging.getLogger(__name__)


class MockAnalysis:
    """Measurements of all finished runs, shown by the analysis GUI."""

    def __init__(self, params: WashModelParameters, seed: int | None = None):
        self.params = params
        self.rng = random.Random(seed)
        self.runs: list[SimRun] = []
        self.active_runs = 0
        """Tests currently on the platform."""
        self.version = 0
        """Increases whenever measurements change (lets the GUI skip redrawing)."""
        self._lock = threading.Lock()

    def run_started(self) -> None:
        with self._lock:
            self.active_runs += 1

    def run_ended(self) -> None:
        with self._lock:
            self.active_runs -= 1

    def evaluate_run(self, process_name: str, request: TestRequest) -> SimRun:
        """Apply the wash model to every wash of a finished test and record the measurements."""
        lines = protocol_lines(request.protocol)
        with self._lock:
            run = SimRun(number=len(self.runs) + 1, process_name=process_name)
            run.coverage_points.append((0, run.coverage))
            for wash in range(1, request.n_washes + 1):
                result = evaluate(lines, self.params, self.rng)
                run.washes = wash
                run.coverage *= 1 - result.loss / 100
                run.non_empty_wells.append((wash, self.params.wells - result.empty_wells))
                if wash in request.coverage_checks:
                    run.coverage_points.append((wash, run.coverage))
            self.runs.append(run)
            self.version += 1
        logger.info("mock analysis of %s: coverage %.1f %% after %d washes", process_name, run.coverage, run.washes)
        return run

    def runs_snapshot(self) -> list[SimRun]:
        with self._lock:
            return [
                SimRun(
                    number=r.number,
                    process_name=r.process_name,
                    coverage=r.coverage,
                    washes=r.washes,
                    coverage_points=list(r.coverage_points),
                    non_empty_wells=list(r.non_empty_wells),
                )
                for r in self.runs
            ]


class MockAnalysisBackend(PlatformBackend):
    """The platform backend (real orchestrator and BlueWasher) with the mock analysis after each finished process.

    Like in the simulation, results contain no images: the measurements are only shown in the analysis GUI.
    """

    def __init__(self, settings: Settings, analysis: MockAnalysis):
        super().__init__(settings)
        self.analysis = analysis

    async def _run_process(
        self, run_id: str, protocol_name: str, request: TestRequest, out_dir: Path
    ) -> list[tuple[int, Path]]:
        self.analysis.run_started()
        try:
            images = await super()._run_process(run_id, protocol_name, request, out_dir)
        finally:
            self.analysis.run_ended()
        self.analysis.evaluate_run(run_id, request)
        return images
