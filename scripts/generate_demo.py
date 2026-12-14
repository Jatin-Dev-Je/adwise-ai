"""Export the original synthetic campaign dataset as CSV."""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api"))
from app.demo import demo_csv

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("destination", type=Path)
parser.add_argument("--end", type=date.fromisoformat, default=None)
args = parser.parse_args()
args.destination.write_bytes(demo_csv(args.end))
print(args.destination)
