import argparse
import logging
from pathlib import Path

import uvicorn

from interface_service.app import create_app
from interface_service.backend import parse_address
from interface_service.config import Settings
from interface_service.sim.settings import SimSettings

MOCK_ANALYSIS_MAX_RPM = 2000
"""Mock Chris' protocols run on the real BlueWasher with --mock-analysis."""


def main() -> None:
    defaults = Settings()
    parser = argparse.ArgumentParser(description="BlueWasher interface service")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument("--data-dir", type=Path, default=defaults.data_dir)
    parser.add_argument("--max-parallel", type=int, default=defaults.max_parallel)
    parser.add_argument("--max-washes", type=int, default=defaults.max_washes, help="largest n_washes accepted")
    parser.add_argument(
        "--bluewasher-address",
        default=defaults.bluewasher_address,
        help="host:port of the BlueWasher SiLA server (default: find it by SiLA discovery)",
    )
    parser.add_argument("--orchestrator-host", default=defaults.orchestrator_host)
    parser.add_argument("--orchestrator-port", type=int, default=defaults.orchestrator_port)
    parser.add_argument(
        "--start-processes",
        action="store_true",
        help="start the added processes on the orchestrator (default: only add them, they are started by hand)",
    )
    parser.add_argument(
        "--mock-analysis",
        action="store_true",
        help="real cage2: compute the measurements with the wash model after each process, GUI with mock Chris",
    )
    parser.add_argument(
        "--mock-chris-max-rpm",
        type=int,
        default=None,
        help=f"highest rotor speed mock Chris uses (default: {MOCK_ANALYSIS_MAX_RPM} with --mock-analysis, "
        f"{defaults.sim.mock_chris_max_rpm} with --sim)",
    )
    parser.add_argument("--sim", action="store_true", help="run on a simulated cage2 with a GUI instead of the real one")
    parser.add_argument("--gui-port", type=int, default=defaults.sim.gui_port, help="port of the GUI (--sim, --mock-analysis)")
    parser.add_argument("--seed", type=int, default=None, help="seed of the wash model and mock Chris")
    args = parser.parse_args()
    if args.bluewasher_address is not None:
        try:
            parse_address(args.bluewasher_address)
        except ValueError as e:
            parser.error(f"--bluewasher-address: {e}")
    if args.sim and args.mock_analysis:
        parser.error("--mock-analysis runs on the real cage2 and cannot be combined with --sim")
    max_rpm = args.mock_chris_max_rpm
    if max_rpm is None:
        max_rpm = MOCK_ANALYSIS_MAX_RPM if args.mock_analysis else defaults.sim.mock_chris_max_rpm

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for noisy in ("Scheduler logger", "laborchestrator", "pythonlab", "werkzeug", "httpx"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    settings = Settings(
        data_dir=args.data_dir,
        max_parallel=args.max_parallel,
        max_washes=args.max_washes,
        bluewasher_address=args.bluewasher_address,
        orchestrator_host=args.orchestrator_host,
        orchestrator_port=args.orchestrator_port,
        start_processes=args.start_processes,
        mock_analysis=args.mock_analysis,
        mode="sim" if args.sim else "platform",
        sim=SimSettings(
            gui_port=args.gui_port,
            seed=args.seed,
            service_url=f"http://localhost:{args.port}",
            mock_chris_max_rpm=max_rpm,
        ),
    )
    uvicorn.run(create_app(settings), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
