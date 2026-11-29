"""Run the reference scenario or replay a save without starting the website."""

import argparse
import sys
from dataclasses import asdict
from pathlib import Path

from ..core.paths import WEB_DATA
from . import REFERENCE_SCENARIO, ObservedBaseline, Scenario, Simulation, load_save
from .codec import canonical_bytes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=WEB_DATA)
    parser.add_argument("--scenario", type=Path, help="Read a scenario definition from a JSON file")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Review the municipalities in seed order")
    demo.add_argument("--seed", type=int, default=42)
    demo.add_argument("--save", action="store_true", help="Print the save document")
    restore = commands.add_parser("replay", help="Load a save and replay its commands")
    restore.add_argument("save_file", type=Path)
    args = parser.parse_args()

    try:
        baseline = ObservedBaseline.load(args.data_dir)
        scenario = Scenario.load(args.scenario.read_bytes()) if args.scenario else REFERENCE_SCENARIO
        if args.command == "demo":
            simulation = Simulation(baseline, scenario, args.seed)
            while municipality := simulation.current_municipality():
                simulation.apply_action({"type": "mark_reviewed", "municipality": municipality.id})
                simulation.advance()
            if args.save:
                sys.stdout.buffer.write(simulation.save() + b"\n")
                return
        else:
            simulation = load_save(args.save_file.read_bytes(), baseline, scenario)
        state = simulation.observe()
        result = {
            "state": asdict(state),
            "state_sha256": simulation.state_hash(),
            "events": [asdict(event) for event in simulation.events],
            "municipalities": [asdict(baseline.municipality(identifier)) for identifier in state.order],
        }
        sys.stdout.buffer.write(canonical_bytes(result) + b"\n")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
