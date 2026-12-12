"""Report generation for vulnerability audit."""

import json
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional

REPO_ROOT = Path(__file__).parent.parent.parent
OUTPUT_DIR = REPO_ROOT / "vuln-audit-output"

SEVERITY_ORDER = ["critical", "high", "medium", "low"]

OSV_API_URL = "https://api.osv.dev/v1/vulns"

# Retry configuration
MAX_RETRIES = 3
BASE_RETRY_DELAY = 1.0  # seconds
MAX_RETRY_DELAY = 10.0  # seconds


def _make_osv_request(req: urllib.request.Request, timeout: int, max_retries: int = MAX_RETRIES) -> Optional[Dict[str, Any]]:
    """Make HTTP request to OSV API with retry logic."""
    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:  # Rate limited
                delay = min(BASE_RETRY_DELAY * (2 ** attempt), MAX_RETRY_DELAY)
                print(f"Rate limited by OSV API, retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})")
                time.sleep(delay)
                continue
            elif e.code >= 500:  # Server error
                delay = min(BASE_RETRY_DELAY * (2 ** attempt), MAX_RETRY_DELAY)
                print(f"OSV API server error {e.code}, retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})")
                time.sleep(delay)
                continue
            else:
                # Client error (4xx other than 429) - don't retry
                print(f"OSV API client error: {e.code} {e.reason}")
                return None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            if attempt < max_retries - 1:
                delay = min(BASE_RETRY_DELAY * (2 ** attempt), MAX_RETRY_DELAY)
                print(f"OSV API request failed: {e}, retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})")
                time.sleep(delay)
                continue
            else:
                print(f"OSV API request failed after {max_retries} attempts: {e}")
                return None
    return None


def _fetch_severity_from_osv(vuln_ids: List[str]) -> Dict[str, str]:
    """Fetch severity ratings from OSV API for a list of vulnerability IDs."""
    if not vuln_ids:
        return {}

    # OSV batch API accepts up to 1000 IDs per request
    # We'll batch in chunks of 1000
    severity_map = {}
    chunk_size = 1000

    for i in range(0, len(vuln_ids), chunk_size):
        chunk = vuln_ids[i:i + chunk_size]
        # Try batch request first
        req = urllib.request.Request(
            OSV_API_URL,
            data=json.dumps({"ids": chunk}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        data = _make_osv_request(req, timeout=30)

        if data is not None:
            for vuln in data.get("vulns", []):
                vuln_id = vuln.get("id")
                if vuln_id:
                    severity_map[vuln_id] = _extract_severity_from_osv_vuln(vuln)
        else:
            # If batch fails, try individual requests for this chunk
            print(f"Batch request failed for {len(chunk)} vulnerabilities, trying individual requests...")
            for vuln_id in chunk:
                req = urllib.request.Request(
                    f"{OSV_API_URL}/{vuln_id}",
                    headers={"Content-Type": "application/json"},
                    method="GET",
                )
                vuln_data = _make_osv_request(req, timeout=10)
                if vuln_data is not None:
                    severity_map[vuln_id] = _extract_severity_from_osv_vuln(vuln_data)
                else:
                    severity_map[vuln_id] = "low"  # default on failure

    return severity_map


def _extract_severity_from_osv_vuln(vuln: Dict[str, Any]) -> str:
    """Extract severity from OSV vulnerability object."""
    # First try database_specific.severity which gives "CRITICAL", "HIGH", "MODERATE", "LOW"
    db_severity = vuln.get("database_specific", {}).get("severity", "").upper()
    if db_severity == "CRITICAL":
        return "critical"
    elif db_severity == "HIGH":
        return "high"
    elif db_severity == "MODERATE":
        return "medium"
    elif db_severity == "LOW":
        return "low"

    # Fallback: try to parse CVSS vector from severity array
    severity_info = vuln.get("severity", [])
    for s in severity_info:
        if s.get("type") == "CVSS_V3":
            score_str = s.get("score", "")
            # Try to parse CVSS vector for numeric score
            # Format: "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H"
            # We'll just use the CVSS_V4 if available or try to calculate
            # For now, use the vector to estimate - this is complex, so default to low
            pass
        elif s.get("type") == "CVSS_V4":
            # CVSS_V4 format might have numeric score
            score = s.get("score", 0)
            if isinstance(score, (int, float)):
                if score >= 9.0:
                    return "critical"
                elif score >= 7.0:
                    return "high"
                elif score >= 4.0:
                    return "medium"
                else:
                    return "low"

    return "low"  # default


def _extract_severity(vuln: Dict[str, Any], severity_map: Dict[str, str]) -> str:
    """Extract severity from vulnerability data, using pre-fetched OSV data."""
    # First check if severity is embedded in the vuln data (e.g., from test data or direct API response)
    db_severity = vuln.get("database_specific", {}).get("severity", "").upper()
    if db_severity == "CRITICAL":
        return "critical"
    elif db_severity == "HIGH":
        return "high"
    elif db_severity == "MODERATE":
        return "medium"
    elif db_severity == "LOW":
        return "low"

    # Fallback to pre-fetched OSV data
    vuln_id = vuln.get("id", "")
    if vuln_id in severity_map:
        return severity_map[vuln_id]

    # Fallback to checking if severity is in the vuln data (CVSS vectors)
    severity_info = vuln.get("severity", [])
    for s in severity_info:
        if s.get("type") == "CVSS_V3":
            score = s.get("score", 0)
            if isinstance(score, (int, float)):
                if score >= 9.0:
                    return "critical"
                elif score >= 7.0:
                    return "high"
                elif score >= 4.0:
                    return "medium"
                else:
                    return "low"
        elif s.get("type") == "CVSS_V4":
            score = s.get("score", 0)
            if isinstance(score, (int, float)):
                if score >= 9.0:
                    return "critical"
                elif score >= 7.0:
                    return "high"
                elif score >= 4.0:
                    return "medium"
                else:
                    return "low"
    return "low"  # default


def _normalize_vuln(pkg: Dict[str, Any], vuln: Dict[str, Any], source: str, severity_map: Dict[str, str]) -> Dict[str, Any]:
    """Normalize a single vulnerability entry."""
    return {
        "package": pkg["name"],
        "installed_version": pkg["version"],
        "cve_id": vuln.get("id", "UNKNOWN"),
        "severity": _extract_severity(vuln, severity_map),
        "description": vuln.get("description", vuln.get("details", vuln.get("summary", "No description available"))),
        "fix_versions": vuln.get("fix_versions", []),
        "aliases": vuln.get("aliases", []),
        "source": source,  # "prod" or "dev"
    }


def generate_combined_report(
    prod_results: List[Dict],
    dev_results: List[Dict],
    output_dir: Path = None,
    skip_osv: bool = False,
) -> Dict[str, Any]:
    """Generate combined vulnerability report from both scans."""
    if output_dir is None:
        output_dir = OUTPUT_DIR

    # First pass: collect all vulnerability IDs for batch severity lookup
    vuln_ids = []
    for pkg in prod_results:
        for vuln in pkg.get("vulns", []):
            if vuln.get("id"):
                vuln_ids.append(vuln["id"])
    for pkg in dev_results:
        for vuln in pkg.get("vulns", []):
            if vuln.get("id"):
                vuln_ids.append(vuln["id"])

    # Fetch severity from OSV API (unless skipped)
    if skip_osv:
        severity_map = {}
        print("Skipping OSV severity fetch (--skip-osv)")
    else:
        print(f"Fetching severity for {len(vuln_ids)} vulnerabilities from OSV...")
        severity_map = _fetch_severity_from_osv(vuln_ids)
        print(f"Fetched severity for {len(severity_map)} vulnerabilities")

    # Second pass: normalize vulnerabilities with severity
    all_vulns = []

    for pkg in prod_results:
        for vuln in pkg.get("vulns", []):
            all_vulns.append(_normalize_vuln(pkg, vuln, "prod", severity_map))

    for pkg in dev_results:
        for vuln in pkg.get("vulns", []):
            all_vulns.append(_normalize_vuln(pkg, vuln, "dev", severity_map))

    # Sort by severity (critical first), then by package name
    severity_rank = {s: i for i, s in enumerate(SEVERITY_ORDER)}
    all_vulns.sort(key=lambda v: (severity_rank.get(v["severity"], 99), v["package"]))

    # Build summary
    by_severity = {s: 0 for s in SEVERITY_ORDER}
    by_source = {"prod": 0, "dev": 0}
    for v in all_vulns:
        by_severity[v["severity"]] += 1
        by_source[v["source"]] += 1

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total": len(all_vulns),
            "by_severity": by_severity,
            "by_source": by_source,
        },
        "vulnerabilities": all_vulns,
    }

    # Write JSON output
    output_dir.mkdir(exist_ok=True)
    (output_dir / "vuln-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


def generate_markdown_summary(report: Dict[str, Any], output_dir: Path = None) -> str:
    """Generate human-readable Markdown summary from combined report."""
    if output_dir is None:
        output_dir = OUTPUT_DIR

    lines = [
        "# Vulnerability Audit Summary",
        "",
        f"**Generated:** {report['generated_at']}",
        "",
        "## Summary",
        "",
        f"- **Total Vulnerabilities:** {report['summary']['total']}",
        f"- **Critical:** {report['summary']['by_severity']['critical']}",
        f"- **High:** {report['summary']['by_severity']['high']}",
        f"- **Medium:** {report['summary']['by_severity']['medium']}",
        f"- **Low:** {report['summary']['by_severity']['low']}",
        f"- **Production Dependencies:** {report['summary']['by_source']['prod']}",
        f"- **Development Dependencies:** {report['summary']['by_source']['dev']}",
        "",
    ]

    if report['summary']['total'] == 0:
        lines.append("✅ **No vulnerabilities found.** All dependencies are clean.")
        lines.append("")
        md = "\n".join(lines)
        output_dir.mkdir(exist_ok=True)
        (output_dir / "vuln-summary.md").write_text(md, encoding="utf-8")
        return md

    # Group by severity
    for severity in SEVERITY_ORDER:
        vulns = [v for v in report['vulnerabilities'] if v['severity'] == severity]
        if not vulns:
            continue

        lines.append(f"## {severity.capitalize()} Severity")
        lines.append("")

        for v in vulns:
            lines.append(f"### {v['package']} {v['installed_version']} ({v['source']})")
            lines.append("")
            lines.append(f"- **CVE:** {v['cve_id']}")
            if v['aliases']:
                lines.append(f"- **Aliases:** {', '.join(v['aliases'])}")
            lines.append(f"- **Description:** {v['description'][:500]}{'...' if len(v['description']) > 500 else ''}")
            if v['fix_versions']:
                lines.append(f"- **Fixed in:** {', '.join(v['fix_versions'])}")
            else:
                lines.append("- **Fixed in:** No fix version available")
            lines.append("")

    md = "\n".join(lines)
    output_dir.mkdir(exist_ok=True)
    (output_dir / "vuln-summary.md").write_text(md, encoding="utf-8")
    return md


def generate_update_plan(report: Dict[str, Any], output_dir: Path = None) -> str:
    """Generate update plan with prioritized recommendations."""
    if output_dir is None:
        output_dir = OUTPUT_DIR

    lines = [
        "# Vulnerability Update Plan",
        "",
        f"**Generated:** {report['generated_at']}",
        "",
        "## Priority Guidelines",
        "",
        "1. **Critical/High (prod)** — Update immediately, run full test suite",
        "2. **Critical/High (dev)** — Update before next CI run",
        "3. **Medium (prod)** — Schedule within sprint, test thoroughly",
        "4. **Medium (dev)** — Update at convenience",
        "5. **Low** — Update during routine maintenance",
        "",
    ]

    if report['summary']['total'] == 0:
        lines.append("✅ **No updates needed.** All dependencies are secure.")
        lines.append("")
        md = "\n".join(lines)
        output_dir.mkdir(exist_ok=True)
        (output_dir / "update-plan.md").write_text(md, encoding="utf-8")
        return md

    # Critical/High - prod
    critical_high_prod = [v for v in report['vulnerabilities']
                          if v['severity'] in ('critical', 'high') and v['source'] == 'prod']
    if critical_high_prod:
        lines.append("## 🔴 Immediate Action Required (Critical/High - Production)")
        lines.append("")
        for v in critical_high_prod:
            fix_info = f" → **{v['fix_versions'][0]}**" if v['fix_versions'] else " → **No fix available**"
            lines.append(f"- **{v['package']}** {v['installed_version']}{fix_info} ({v['cve_id']})")
        lines.append("")

    # Critical/High - dev
    critical_high_dev = [v for v in report['vulnerabilities']
                         if v['severity'] in ('critical', 'high') and v['source'] == 'dev']
    if critical_high_dev:
        lines.append("## 🟠 High Priority (Critical/High - Development)")
        lines.append("")
        for v in critical_high_dev:
            fix_info = f" → **{v['fix_versions'][0]}**" if v['fix_versions'] else " → **No fix available**"
            lines.append(f"- **{v['package']}** {v['installed_version']}{fix_info} ({v['cve_id']})")
        lines.append("")

    # Medium - prod
    medium_prod = [v for v in report['vulnerabilities']
                   if v['severity'] == 'medium' and v['source'] == 'prod']
    if medium_prod:
        lines.append("## 🟡 Scheduled (Medium - Production)")
        lines.append("")
        for v in medium_prod:
            fix_info = f" → **{v['fix_versions'][0]}**" if v['fix_versions'] else " → **No fix available**"
            lines.append(f"- **{v['package']}** {v['installed_version']}{fix_info} ({v['cve_id']})")
        lines.append("")

    # Medium - dev
    medium_dev = [v for v in report['vulnerabilities']
                  if v['severity'] == 'medium' and v['source'] == 'dev']
    if medium_dev:
        lines.append("## 🟢 At Convenience (Medium - Development)")
        lines.append("")
        for v in medium_dev:
            fix_info = f" → **{v['fix_versions'][0]}**" if v['fix_versions'] else " → **No fix available**"
            lines.append(f"- **{v['package']}** {v['installed_version']}{fix_info} ({v['cve_id']})")
        lines.append("")

    # Low
    low_vulns = [v for v in report['vulnerabilities'] if v['severity'] == 'low']
    if low_vulns:
        lines.append("## ⚪ Routine Maintenance (Low Severity)")
        lines.append("")
        for v in low_vulns:
            fix_info = f" → **{v['fix_versions'][0]}**" if v['fix_versions'] else " → **No fix available**"
            lines.append(f"- **{v['package']}** {v['installed_version']}{fix_info} ({v['cve_id']}) [{v['source']}]")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## Next Steps")
    lines.append("")
    lines.append("1. Review each package update for breaking changes (check changelogs)")
    lines.append("2. Update `requirements.txt` or `requirements-dev.txt` with pinned secure versions")
    lines.append("3. Run `pip install -r backend/requirements.txt` and `pip install -r backend/requirements-dev.txt`")
    lines.append("4. Execute full test suite: `pytest backend/tests`")
    lines.append("5. Re-run vulnerability audit to confirm fixes")
    lines.append("6. Commit updated requirements files")

    md = "\n".join(lines)
    output_dir.mkdir(exist_ok=True)
    (output_dir / "update-plan.md").write_text(md, encoding="utf-8")
    return md