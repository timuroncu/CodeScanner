# 🛡️ Agentic SAST Pipeline

**AI-Powered Static Application Security Testing**

> A modular, production-ready security analysis pipeline that combines Semgrep static analysis with dual-LLM AI triage to deliver high-confidence vulnerability detection, automated fix generation, and verification — all from a single CLI command.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    A["📥 Stage 1: Repository Ingestion"] --> B["🔍 Stage 2: Semgrep Analysis"]
    B --> C["🤖 Stage 3: AI Triage — OpenAI"]
    B --> D["🤖 Stage 4: AI Triage — Anthropic"]
    B --> I["🤖 Stage 4.5: AI Triage — OpenRouter"]
    C --> E["🤝 Stage 5: Consensus Engine"]
    D --> E
    I --> E
    E --> F["🔧 Stage 6: Auto-Fix Generation"]
    F --> G["✅ Stage 7: Fix Verification"]
    G --> H["📊 Stage 8: Report Generation"]

    style A fill:#1e3a5f,color:#fff
    style B fill:#2d5a27,color:#fff
    style C fill:#5a3e8a,color:#fff
    style D fill:#5a3e8a,color:#fff
    style I fill:#5a3e8a,color:#fff
    style E fill:#8a6d3b,color:#fff
    style F fill:#3b6e8a,color:#fff
    style G fill:#2d7a4f,color:#fff
    style H fill:#8a3b3b,color:#fff
```

---

## ✨ Features

- **Multi-Agent AI Triage** — Independent analysis by OpenAI, Anthropic, and OpenRouter models for unbiased vulnerability assessment
- **Multi-LLM Consensus** — N-way cross-validation engine that resolves conflicting verdicts and computes combined confidence scores
- **Auto-Fix Generation** — AI-generated security patches with contextual understanding of the codebase
- **Fix Verification** — Automated re-scanning and syntax validation to ensure fixes are correct
- **Rich Terminal Output** — Beautiful, real-time progress display with color-coded severity indicators
- **Configurable Thresholds** — Fine-tune confidence and severity filters to match your risk tolerance
- **Async Parallel Execution** — Concurrent AI agent processing for faster scan times
- **Noise Reduction** — Dramatically reduces false positives from raw static analysis (typically 60–80% reduction)

---

## 📋 Prerequisites

| Requirement | Version | Purpose |
|---|---|---|
| Python | 3.12+ | Runtime |
| Git | 2.x+ | Repository cloning |
| Semgrep CLI | Latest | Static analysis engine |

Install Semgrep:

```bash
pip install semgrep
```

---

## 🚀 Installation

```bash
# Clone the repository
git clone https://github.com/your-org/agentic-sast.git
cd agentic-sast

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys
```

---

## 💻 Usage

```bash
# Scan a repository
python main.py https://github.com/example/repo

# The pipeline will:
#   1. Clone the repository
#   2. Run Semgrep static analysis
#   3. Triage findings with AI agents
#   4. Generate and verify fixes
#   5. Produce a comprehensive report
```

### Exit Codes

| Code | Meaning |
|---|---|
| `0` | Scan completed — no true positive findings |
| `1` | Scan completed — true positive findings detected |
| `2` | Error — configuration issue, pipeline failure, or user interrupt |

---

## 🔄 Pipeline Stages

### Stage 1: Repository Ingestion
Clones the target GitHub repository, discovers analyzable files, and applies size/count filters based on `MAX_FILES` and `MAX_FILE_SIZE_KB` settings.

### Stage 2: Semgrep Analysis
Runs Semgrep with the `auto` ruleset against the cloned codebase. Parses structured JSON output into internal finding models with severity, CWE, and OWASP classifications.

### Stage 3: AI Triage — OpenAI Agent
Each Semgrep finding is sent to the OpenAI model with surrounding code context. The agent evaluates data flow, reachability, and exploitability to produce a structured verdict (TRUE_POSITIVE, FALSE_POSITIVE, or NEEDS_REVIEW).

### Stage 4: AI Triage — Anthropic Agent
Independently analyzes the same findings using Claude. The parallel, independent analysis ensures no single model's blind spots go unchallenged.

### Stage 5: Consensus Engine
Compares verdicts from both AI agents. Unanimous agreements are accepted directly. Disagreements are resolved through confidence-weighted voting or escalated for manual review.

### Stage 6: Auto-Fix Generation
For confirmed true positives, the AI generates targeted security patches — parameterized queries for SQLi, output encoding for XSS, environment variables for hardcoded secrets, etc.

### Stage 7: Fix Verification
Each generated fix is validated through re-scanning with Semgrep, syntax checking, and test execution to ensure correctness and prevent regressions.

### Stage 8: Report Generation
Produces the final security report in three formats: machine-readable JSON, human-readable Markdown, and rich terminal output with color-coded findings.

---

## ⚙️ Configuration Reference

All configuration is managed through environment variables (`.env` file).

| Variable | Description | Default | Required |
|---|---|---|---|
| `OPENAI_API_KEY` | OpenAI API key for GPT-based triage | — | ✅ |
| `ANTHROPIC_API_KEY` | Anthropic API key for Claude-based triage | — | ✅ |
| `OPENROUTER_API_KEY` | OpenRouter API key for OpenRouter triage | — | ❌ |
| `OPENAI_MODEL` | OpenAI model identifier | `gpt-5.4-mini` | ❌ |
| `ANTHROPIC_MODEL` | Anthropic model identifier | `claude-opus-4-8` | ❌ |
| `OPENROUTER_MODEL` | OpenRouter model identifier | `openai/gpt-oss-20b:free` | ❌ |
| `TEMP_DIR` | Temporary directory for cloned repos | `./temp` | ❌ |
| `REPORT_DIR` | Output directory for generated reports | `./reports` | ❌ |
| `MAX_FILES` | Maximum number of files to scan | `150` | ❌ |
| `MAX_FILE_SIZE_KB` | Maximum file size to analyze (KB) | `300` | ❌ |
| `MAX_CONCURRENT_AGENTS` | Parallel AI agent limit | `5` | ❌ |
| `SEMGREP_TIMEOUT` | Semgrep scan timeout (seconds) | `300` | ❌ |
| `CONFIDENCE_THRESHOLD` | Minimum confidence to report a finding (%) | `75` | ❌ |
| `SEVERITY_THRESHOLD` | Minimum severity level to report | `MEDIUM` | ❌ |
| `ENABLE_AUTO_FIX` | Enable automatic fix generation | `true` | ❌ |
| `ENABLE_VERIFICATION` | Enable fix verification stage | `true` | ❌ |
| `LOG_LEVEL` | Logging verbosity | `INFO` | ❌ |

---

## 📄 Output Formats

### JSON (`reports/<scan-id>.json`)
Machine-readable structured report with full metadata, finding details, AI reasoning, fixes, and verification results. Ideal for CI/CD integration and programmatic consumption.

### Markdown (`reports/<scan-id>.md`)
Human-readable report with executive summary, findings table, detailed analysis sections, fix diffs, and risk assessment. Suitable for code review and stakeholder communication.

### Terminal
Real-time rich-formatted output with progress indicators, severity-coded findings, and summary statistics displayed directly in the console during scan execution.

---

## 📁 Project Structure

```
CodeScanner/
├── main.py                          # CLI entry point
├── requirements.txt                 # Python dependencies
├── .env.example                     # Environment configuration template
├── .gitignore                       # Git ignore rules
├── README.md                        # Project documentation
├── config/
│   ├── __init__.py
│   └── settings.py                  # Pydantic settings management
├── models/
│   ├── __init__.py
│   ├── findings.py                  # Finding & vulnerability models
│   └── report.py                    # Report & summary models
├── pipeline/
│   ├── __init__.py
│   ├── orchestrator.py              # Main pipeline orchestrator
│   └── stages/
│       ├── __init__.py
│       ├── ingestion.py             # Repository cloning & file discovery
│       ├── semgrep_scan.py          # Semgrep analysis runner
│       ├── ai_triage.py             # AI-powered finding triage
│       ├── consensus.py             # Multi-agent consensus engine
│       ├── fix_generation.py        # Automated fix generation
│       ├── verification.py          # Fix verification & validation
│       └── reporting.py             # Report generation (JSON/MD/Terminal)
├── agents/
│   ├── __init__.py
│   ├── base.py                      # Base agent interface
│   ├── openai_agent.py              # OpenAI GPT agent implementation
│   ├── claude_agent.py              # Anthropic Claude agent implementation
│   └── openrouter_agent.py          # OpenRouter agent implementation
├── utils/
│   ├── __init__.py
│   ├── git_utils.py                 # Git operations helper
│   ├── file_utils.py                # File system utilities
│   └── logging.py                   # Structured logging setup
└── examples/
    ├── example_report.json          # Sample JSON report output
    ├── example_report.md            # Sample Markdown report output
    └── example_vulnerability_lifecycle.md  # Vulnerability lifecycle walkthrough
```

---

## 🗺️ Future Roadmap

- [ ] **GitHub Actions Integration** — Run scans automatically on push/PR events
- [ ] **PR Comment Bot** — Post findings directly as GitHub PR review comments
- [ ] **CodeQL Support** — Add CodeQL as an alternative/complementary analysis engine
- [ ] **Local LLM Support** — Ollama integration for air-gapped environments
- [ ] **CI/CD Pipeline Templates** — Ready-to-use workflow files for GitHub Actions, GitLab CI, and Jenkins
- [ ] **Web Dashboard** — Browser-based UI for viewing scan history and trends
- [ ] **Distributed Workers** — Scale AI triage across multiple worker nodes for large codebases

---

## 📝 License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

<p align="center">
  <em>Built with 🤖 AI-powered security analysis</em>
</p>
