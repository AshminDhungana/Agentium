"""Tests for report generation."""

import json
import tempfile
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from vuln_audit.report import generate_combined_report, SEVERITY_ORDER, generate_markdown_summary, generate_update_plan


def test_severity_order():
    assert SEVERITY_ORDER == ["critical", "high", "medium", "low"]


def test_generate_combined_report_basic():
    prod = [{
        "name": "requests",
        "version": "2.25.0",
        "vulns": [{
            "id": "CVE-2021-1234",
            "description": "Test vulnerability",
            "fix_versions": ["2.25.1"],
            "aliases": ["GHSA-xxxx"],
            "database_specific": {"severity": "CRITICAL"}
        }]
    }]
    dev = [{
        "name": "pytest",
        "version": "6.0.0",
        "vulns": [{
            "id": "CVE-2022-5678",
            "description": "Another test",
            "fix_versions": ["6.0.1"],
            "aliases": [],
            "database_specific": {"severity": "MODERATE"}
        }]
    }]

    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        result = generate_combined_report(prod, dev, output_dir)

    assert "generated_at" in result
    assert "summary" in result
    assert "vulnerabilities" in result
    assert len(result["vulnerabilities"]) == 2
    assert result["summary"]["total"] == 2
    assert result["summary"]["by_severity"]["critical"] == 1
    assert result["summary"]["by_severity"]["medium"] == 1
    assert result["summary"]["by_source"]["prod"] == 1
    assert result["summary"]["by_source"]["dev"] == 1


def test_generate_combined_report_empty():
    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        result = generate_combined_report([], [], output_dir)
    assert result["summary"]["total"] == 0
    assert result["vulnerabilities"] == []


def test_generate_markdown_summary_empty():
    report = {
        "generated_at": "2026-12-12T00:00:00Z",
        "summary": {"total": 0, "by_severity": {"critical": 0, "high": 0, "medium": 0, "low": 0}, "by_source": {"prod": 0, "dev": 0}},
        "vulnerabilities": []
    }
    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        md = generate_markdown_summary(report, output_dir)
    assert "# Vulnerability Audit Summary" in md
    assert "No vulnerabilities found" in md
    assert "All dependencies are clean" in md


def test_generate_markdown_summary_with_vulns():
    report = {
        "generated_at": "2026-12-12T00:00:00Z",
        "summary": {"total": 2, "by_severity": {"critical": 1, "high": 0, "medium": 1, "low": 0}, "by_source": {"prod": 1, "dev": 1}},
        "vulnerabilities": [
            {"package": "requests", "installed_version": "2.25.0", "cve_id": "CVE-2021-1234", "severity": "critical", "description": "Critical issue", "fix_versions": ["2.25.1"], "aliases": ["GHSA-1234"], "source": "prod"},
            {"package": "pytest", "installed_version": "6.0.0", "cve_id": "CVE-2022-5678", "severity": "medium", "description": "Medium issue", "fix_versions": ["6.0.1"], "aliases": [], "source": "dev"},
        ]
    }
    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        md = generate_markdown_summary(report, output_dir)
    assert "## Summary" in md
    assert "- **Total Vulnerabilities:** 2" in md  # matches actual format
    assert "**Critical:** 1" in md
    assert "**Medium:** 1" in md
    assert "## Critical Severity" in md  # matches actual format
    assert "requests" in md
    assert "CVE-2021-1234" in md
    assert "2.25.1" in md  # fix version
    assert "prod" in md


def test_generate_update_plan_empty():
    report = {"generated_at": "2026-12-12T00:00:00Z", "summary": {"total": 0}, "vulnerabilities": []}
    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        md = generate_update_plan(report, output_dir)
    assert "# Vulnerability Update Plan" in md
    assert "No updates needed" in md
    assert "All dependencies are secure" in md


def test_generate_update_plan_with_fixable():
    report = {
        "generated_at": "2026-12-12T00:00:00Z",
        "summary": {"total": 2},
        "vulnerabilities": [
            {"package": "requests", "installed_version": "2.25.0", "cve_id": "CVE-2021-1234", "severity": "critical", "fix_versions": ["2.25.1", "2.26.0"], "source": "prod"},
            {"package": "pytest", "installed_version": "6.0.0", "cve_id": "CVE-2022-5678", "severity": "medium", "fix_versions": [], "source": "dev"},
        ]
    }
    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        md = generate_update_plan(report, output_dir)
    assert "Immediate Action Required (Critical/High - Production)" in md  # matches actual format (emoji prefix)
    assert "requests" in md
    assert "2.25.1" in md
    assert "pytest" in md
    assert "No fix available" in md  # matches actual format