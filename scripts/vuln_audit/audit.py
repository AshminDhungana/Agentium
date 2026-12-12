"""Vulnerability audit orchestration script."""

import argparse
import subprocess
import json
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

from .report import (
    generate_combined_report,
    generate_markdown_summary,
    generate_update_plan,
)

REPO_ROOT = Path(__file__).parent.parent.parent
DEFAULT_REQUIREMENTS_PROD = REPO_ROOT / "backend" / "requirements.txt"
DEFAULT_REQUIREMENTS_DEV = REPO_ROOT / "backend" / "requirements-dev.txt"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "vuln-audit-output"
DEFAULT_TIMEOUT = 600


def run_pip_audit(requirements_file: Path, timeout: int = DEFAULT_TIMEOUT) -> List[Dict[str, Any]]:
    """Run pip-audit against a requirements file and return parsed JSON results."""
    cmd = [
        "pip-audit",
        "-r", str(requirements_file),
        "--format=json",
        "--desc"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if result.returncode not in (0, 1):  # 0 = no vulns, 1 = vulns found
        raise RuntimeError(f"pip-audit failed: {result.stderr}")
    if not result.stdout.strip():
        return []
    data = json.loads(result.stdout)
    # pip-audit returns {"dependencies": [...]} format
    return data.get("dependencies", [])


def run_scans(
    prod_file: Path,
    dev_file: Path,
    output_dir: Path,
    timeout: int = DEFAULT_TIMEOUT,
) -> Dict[str, List[Dict[str, Any]]]:
    """Run vulnerability scans on both prod and dev requirements."""
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Scanning production dependencies: {prod_file}")
    prod_results = run_pip_audit(prod_file, timeout)

    print(f"Scanning development dependencies: {dev_file}")
    dev_results = run_pip_audit(dev_file, timeout)

    # Save raw JSON outputs
    (output_dir / "vuln-prod.json").write_text(json.dumps(prod_results, indent=2), encoding="utf-8")
    (output_dir / "vuln-dev.json").write_text(json.dumps(dev_results, indent=2), encoding="utf-8")

    return {"prod": prod_results, "dev": dev_results}


def generate_reports(
    prod_results: List[Dict[str, Any]],
    dev_results: List[Dict[str, Any]],
    output_dir: Path,
    skip_osv: bool = False,
) -> Dict[str, Any]:
    """Generate all report outputs from scan results."""
    combined_report = generate_combined_report(prod_results, dev_results, output_dir, skip_osv=skip_osv)
    generate_markdown_summary(combined_report, output_dir)
    generate_update_plan(combined_report, output_dir)
    return combined_report


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Run vulnerability audit on Python requirements files using pip-audit.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "-p", "--prod-file",
        type=Path,
        default=DEFAULT_REQUIREMENTS_PROD,
        help="Path to production requirements.txt file",
    )
    parser.add_argument(
        "-d", "--dev-file",
        type=Path,
        default=DEFAULT_REQUIREMENTS_DEV,
        help="Path to development requirements-dev.txt file",
    )
    parser.add_argument(
        "-o", "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory for reports",
    )
    parser.add_argument(
        "-t", "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help="Timeout in seconds for pip-audit command",
    )
    parser.add_argument(
        "--skip-osv",
        action="store_true",
        help="Skip fetching severity from OSV API (use pip-audit data only)",
    )
    parser.add_argument(
        "--prod-only",
        action="store_true",
        help="Only scan production requirements",
    )
    parser.add_argument(
        "--dev-only",
        action="store_true",
        help="Only scan development requirements",
    )
    return parser.parse_args()


def main() -> int:
    """Main entry point."""
    args = parse_args()

    # Validate arguments
    if args.prod_only and args.dev_only:
        print("Error: Cannot specify both --prod-only and --dev-only", file=sys.stderr)
        return 1

    if not args.prod_file.exists():
        print(f"Error: Production requirements file not found: {args.prod_file}", file=sys.stderr)
        return 1

    if not args.dev_file.exists() and not args.prod_only:
        print(f"Error: Development requirements file not found: {args.dev_file}", file=sys.stderr)
        return 1

    # Run scans
    if args.prod_only:
        print("Running production-only scan...")
        prod_results = run_pip_audit(args.prod_file, args.timeout)
        dev_results = []
    elif args.dev_only:
        print("Running development-only scan...")
        prod_results = []
        dev_results = run_pip_audit(args.dev_file, args.timeout)
    else:
        results = run_scans(args.prod_file, args.dev_file, args.output_dir, args.timeout)
        prod_results = results["prod"]
        dev_results = results["dev"]

    print(f"Prod packages scanned: {len(prod_results)}")
    print(f"Dev packages scanned: {len(dev_results)}")

    # Generate reports
    if args.prod_only or args.dev_only:
        # For single-file scans, create minimal output dir
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "vuln-prod.json").write_text(json.dumps(prod_results, indent=2), encoding="utf-8")
        (args.output_dir / "vuln-dev.json").write_text(json.dumps(dev_results, indent=2), encoding="utf-8")

    report = generate_reports(prod_results, dev_results, args.output_dir, skip_osv=args.skip_osv)

    print(f"\nTotal vulnerabilities found: {report['summary']['total']}")
    print(f"  Critical: {report['summary']['by_severity']['critical']}")
    print(f"  High: {report['summary']['by_severity']['high']}")
    print(f"  Medium: {report['summary']['by_severity']['medium']}")
    print(f"  Low: {report['summary']['by_severity']['low']}")
    print(f"\nReports written to: {args.output_dir}")
    print("  - vuln-report.json (combined JSON)")
    print("  - vuln-summary.md (human-readable summary)")
    print("  - update-plan.md (prioritized update plan)")

    return 0


if __name__ == "__main__":
    sys.exit(main())