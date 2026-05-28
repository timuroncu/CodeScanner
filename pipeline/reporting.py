"""
Stage 8: Reporting
Generates Markdown, JSON, and Rich terminal reports summarizing findings, triage decisions, and fixes.
"""

import os
import json
from datetime import datetime
from typing import Tuple
from models.report import PipelineReport, ScanSummary
from models.vulnerability import VulnerabilityStatus
from config.settings import get_settings
from utils.logging import get_logger, console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

logger = get_logger(__name__)

class ReportingStage:
    """Stage for creating pipeline reports in JSON and Markdown formats, and printing terminal summaries."""
    
    def __init__(self):
        self.settings = get_settings()
        
    async def run(self, report: PipelineReport) -> tuple[str, str]:
        """
        Runs the reporting stage. Outputs to terminal, files, and updates statistics.
        
        Args:
            report: The full PipelineReport model.
            
        Returns:
            A tuple of paths (json_report_path, markdown_report_path).
        """
        repo_name = report.repository.name
        timestamp_str = report.scan_timestamp.strftime("%Y%m%d_%H%M%S")
        
        os.makedirs(self.settings.REPORT_DIR, exist_ok=True)
        
        json_filename = f"{repo_name}_{timestamp_str}_report.json"
        md_filename = f"{repo_name}_{timestamp_str}_report.md"
        
        json_path = os.path.abspath(os.path.join(self.settings.REPORT_DIR, json_filename))
        md_path = os.path.abspath(os.path.join(self.settings.REPORT_DIR, md_filename))
        
        logger.info(f"Generating reports for {repo_name}...")
        
        # 1. Print terminal summary using Rich
        self._print_terminal_summary(report)
        
        # 2. Write JSON report
        with open(json_path, "w", encoding="utf-8") as f:
            f.write(report.to_json())
            
        # 3. Write Markdown report
        markdown_content = self._generate_markdown_report(report)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(markdown_content)
            
        logger.info(f"JSON Report written to: {json_path}")
        logger.info(f"Markdown Report written to: {md_path}")
        
        return json_path, md_path
        
    def _print_terminal_summary(self, report: PipelineReport):
        """Prints a styled Rich terminal dashboard."""
        repo = report.repository
        summary = report.summary
        
        # Header Panel
        header_text = Text()
        header_text.append(f"Agentic SAST Scan Report: {repo.owner}/{repo.name}\n", style="bold cyan")
        header_text.append(f"Repository URL: {repo.url}\n", style="dim")
        header_text.append(f"Commit Hash: {repo.commit_hash[:8]} | Branch: {repo.branch}\n", style="dim")
        header_text.append(f"Duration: {summary.scan_duration_seconds:.2f}s | Version: {report.pipeline_version}", style="dim")
        
        console.print("\n")
        console.print(Panel(header_text, title="[bold green]Scan Meta[/]", border_style="cyan"))
        
        # Findings Table
        findings_table = Table(title="Vulnerabilities Triaged", expand=True)
        findings_table.add_column("ID", style="dim", width=8)
        findings_table.add_column("Rule ID", style="cyan")
        findings_table.add_column("Severity", style="bold")
        findings_table.add_column("Path", style="blue")
        findings_table.add_column("AI Verdict", style="magenta")
        findings_table.add_column("Conf %", justify="right")
        findings_table.add_column("Status")
        
        severity_colors = {
            "CRITICAL": "bold red",
            "HIGH": "red",
            "MEDIUM": "yellow",
            "LOW": "green",
            "INFO": "blue"
        }
        
        for vuln in report.vulnerabilities:
            finding = vuln.get("finding", {})
            status = vuln.get("status")
            severity = vuln.get("severity_level", "MEDIUM")
            confidence = vuln.get("confidence", 0)
            
            # Map status
            status_text = "OPEN"
            status_style = "bold yellow"
            if status == VulnerabilityStatus.UNCERTAIN:
                status_text = "UNCERTAIN"
                status_style = "dim yellow"
            elif status == VulnerabilityStatus.FALSE_POSITIVE:
                status_text = "FALSE POSITIVE"
                status_style = "dim green"
            elif status == VulnerabilityStatus.FIXED:
                status_text = "FIXED"
                status_style = "bold green"
            elif status == VulnerabilityStatus.VERIFIED:
                status_text = "VERIFIED"
                status_style = "bold green"
            elif status == VulnerabilityStatus.REGRESSION:
                status_text = "REGRESSION"
                status_style = "bold red"
                
            verdict = "UNCERTAIN"
            consensus = vuln.get("consensus")
            if consensus:
                verdict = consensus.get("final_verdict", "UNCERTAIN")
                
            # Apply color to severity
            sev_color = severity_colors.get(severity, "white")
            
            findings_table.add_row(
                vuln.get("id", "")[:8],
                finding.get("check_id", "").split(".")[-1],
                Text(severity, style=sev_color),
                f"{finding.get('path')}:{finding.get('start_line')}",
                verdict,
                f"{confidence}%",
                Text(status_text, style=status_style)
            )
            
        if report.vulnerabilities:
            console.print(findings_table)
        else:
            console.print("[green]No vulnerabilities triaged or detected.[/]")
            
        # Summary Box
        summary_text = Text()
        summary_text.append(f"Total Findings: {summary.total_findings}  |  ", style="bold")
        summary_text.append(f"True Positives: {summary.true_positives}  |  ", style="bold red")
        summary_text.append(f"False Positives: {summary.false_positives}  |  ", style="bold green")
        summary_text.append(f"Uncertain: {summary.uncertain}\n", style="bold yellow")
        summary_text.append(f"Patches Generated: {summary.fixes_generated}  |  ", style="bold blue")
        summary_text.append(f"Patches Verified: {summary.fixes_verified}  |  ", style="bold green")
        summary_text.append(f"Verification Failed: {summary.fixes_failed}\n", style="bold red")
        
        # Risk Score
        risk_color = "green"
        if summary.risk_score >= 8:
            risk_color = "red"
        elif summary.risk_score >= 4:
            risk_color = "yellow"
            
        summary_text.append(f"Repository Risk Score: ", style="bold")
        summary_text.append(f"{summary.risk_score:.1f}/10.0", style=f"bold {risk_color}")
        
        console.print(Panel(summary_text, title="[bold green]Scan Summary[/]", border_style="green"))
        
    def _generate_markdown_report(self, report: PipelineReport) -> str:
        """Generates a complete, beautiful Markdown report."""
        repo = report.repository
        summary = report.summary
        
        md = []
        md.append(f"# Agentic SAST Pipeline Scan Report")
        md.append(f"**Target Repository:** [{repo.owner}/{repo.name}]({repo.url})  ")
        md.append(f"**Scan Date:** {report.scan_timestamp.strftime('%Y-%m-%d %H:%M:%S')}  ")
        md.append(f"**Commit:** `{repo.commit_hash}` | **Branch:** `{repo.branch}`  ")
        md.append(f"**Pipeline Version:** `{report.pipeline_version}`  ")
        md.append("\n## Executive Summary")
        
        # Risk score table
        md.append("| Metric | Value | Details |")
        md.append("| :--- | :--- | :--- |")
        
        risk_level = "LOW"
        if summary.risk_score >= 8:
            risk_level = "CRITICAL/HIGH"
        elif summary.risk_score >= 4:
            risk_level = "MEDIUM"
            
        md.append(f"| **Risk Score** | `{summary.risk_score:.1f}/10.0` | Classification: {risk_level} |")
        md.append(f"| **Total Findings** | `{summary.total_findings}` | Discovered by Semgrep static scan |")
        md.append(f"| **True Positives** | `{summary.true_positives}` | Validated by Agent consensus |")
        md.append(f"| **False Positives** | `{summary.false_positives}` | Filtered by Agent consensus |")
        md.append(f"| **AI Patches Generated** | `{summary.fixes_generated}` | Secure fixes proposed |")
        md.append(f"| **AI Patches Verified** | `{summary.fixes_verified}` | Verified via Semgrep re-scan |")
        md.append(f"| **Scan Duration** | `{summary.scan_duration_seconds:.2f}s` | Time to complete scanning and triage |")
        
        md.append("\n## Vulnerabilities List")
        if not report.vulnerabilities:
            md.append("\nNo vulnerabilities were detected or triaged.")
        else:
            md.append("| ID | Rule ID | Severity | File Path & Line | AI Verdict | Confidence | Status |")
            md.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
            
            for v in report.vulnerabilities:
                finding = v.get("finding", {})
                consensus = v.get("consensus", {})
                verdict = consensus.get("final_verdict", "UNCERTAIN") if consensus else "UNCERTAIN"
                
                # Format status
                status_str = "OPEN"
                if v.get("status") == VulnerabilityStatus.UNCERTAIN:
                    status_str = "UNCERTAIN"
                elif v.get("status") == VulnerabilityStatus.FALSE_POSITIVE:
                    status_str = "FALSE POSITIVE"
                elif v.get("status") == VulnerabilityStatus.FIXED:
                    status_str = "FIXED"
                elif v.get("status") == VulnerabilityStatus.VERIFIED:
                    status_str = "VERIFIED"
                elif v.get("status") == VulnerabilityStatus.REGRESSION:
                    status_str = "REGRESSION"
                    
                md.append(
                    f"| `{v.get('id', '')[:8]}` "
                    f"| `{finding.get('check_id', '').split('.')[-1]}` "
                    f"| **{v.get('severity_level')}** "
                    f"| `{finding.get('path')}:{finding.get('start_line')}` "
                    f"| {verdict} "
                    f"| {v.get('confidence')}% "
                    f"| `{status_str}` |"
                )
                
        md.append("\n## Detailed Findings and Remediation")
        for v in report.vulnerabilities:
            finding = v.get("finding", {})
            consensus = v.get("consensus", {})
            verdict = consensus.get("final_verdict", "UNCERTAIN") if consensus else "UNCERTAIN"
            
            md.append(f"---")
            md.append(f"### Vulnerability `{v.get('id', '')[:8]}`: {finding.get('check_id')}")
            md.append(f"- **Severity:** {v.get('severity_level')} | **Confidence:** {v.get('confidence')}%")
            md.append(f"- **File:** `{finding.get('path')}:{finding.get('start_line')}`")
            md.append(f"- **Semgrep Message:** {finding.get('message')}")
            
            md.append("\n#### Code Snippet")
            md.append(f"```\n{finding.get('code_snippet')}\n```")
            
            if consensus:
                md.append("\n#### AI Agent Consensus Reasoning")
                md.append(f"> {consensus.get('aggregation_reasoning')}")
                
                # Show individual agent arguments
                agent_verdicts = consensus.get("agent_verdicts", {})
                if agent_verdicts:
                    md.append("\n**Agent Arguments:**")
                    for agent_name, av in agent_verdicts.items():
                        md.append(f"- **{agent_name.upper()} Agent** (Conf: {av.get('confidence')}%): Verdict: {av.get('verdict')}")
                        md.append(f"  *Reasoning:* {av.get('reasoning')}")
                        if av.get("exploit_scenario"):
                            md.append(f"  *Exploit:* {av.get('exploit_scenario')}")
                            
            # Add patch section if exists
            # We look for a fix matching this vuln ID
            matching_fix = None
            for f_dict in report.fixes:
                if f_dict.get("vulnerability_id") == v.get("id"):
                    matching_fix = f_dict
                    break
                    
            if matching_fix:
                md.append("\n#### AI Proposed Fix")
                md.append(f"**Strategy:** {matching_fix.get('remediation_strategy')}")
                md.append(f"**Explanation:** {matching_fix.get('explanation')}")
                md.append("\n**Unified Patch Diff:**")
                md.append(f"```diff\n{matching_fix.get('unified_diff')}\n```")
                
                # Add verification result if exists
                matching_ver = None
                for ver_dict in report.verification_results:
                    if ver_dict.get("vulnerability_id") == v.get("id"):
                        matching_ver = ver_dict
                        break
                        
                if matching_ver:
                    md.append("\n#### Verification Status")
                    ver_status = "SUCCESS" if matching_ver.get("semgrep_rerun_passed") else "FAILED"
                    md.append(f"- **Status:** `{ver_status}`")
                    md.append(f"- **Details:** {matching_ver.get('details')}")
                    if matching_ver.get("regressions_found"):
                        md.append(f"- **Regressions:** `{matching_ver.get('regressions_found')}`")
                        
        md.append("\n---")
        md.append("Report generated by **Agentic SAST Pipeline**.")
        return "\n".join(md)
