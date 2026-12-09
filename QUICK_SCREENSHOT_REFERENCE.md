# Quick Screenshot Reference Card

## 🚀 Fast Track - Run This

```bash
cd /Users/abhinavgurkar/RedLine
./take_screenshots.sh
```

The script will guide you through all 12 screenshots step-by-step.

---

## 📸 Screenshot Checklist (Manual Mode)

### Terminal Screenshots (2)

```bash
# 1. CLI Help
agentbench --help
# Screenshot → 11_cli_help.png

# 2. Eval Run with Gate Failure
agentbench run --suite baseline
# Screenshot → 01_cli_eval_run.png
```

---

### Browser Screenshots (8)

| # | URL | What to Capture | Filename |
|---|-----|-----------------|----------|
| 3 | `http://localhost:5173` | Homepage with 3 agents | 02_dashboard_homepage.png |
| 4 | `http://localhost:5173/agent` | Agents list table | 03_agents_list.png |
| 5 | Click rag-agent | Agent detail + gate FAIL | 04_agent_detail.png |
| 6 | Click latest run | Run detail with cases | 05_run_detail.png |
| 7 | Click failed case | Expanded transcript | 06_failed_case_transcript.png |
| 8 | `http://localhost:5173/diffs` | Behavioral diffs list | 07_diffs_list.png |
| 9 | Click SILENT_DRIFT diff | Diff viewer detail | 08_diff_viewer.png |
| 10 | (Optional) `http://localhost:5173/load-tests` | Load test report | 12_load_test.png |

---

### File Screenshots (1)

```bash
# 9. GitHub Workflow
code .github/workflows/agentbench-check.yml
# Screenshot → 09_github_workflow.png
```

---

### Diagram (1)

```
# 10. Architecture Diagram
Create in diagrams.net or convert ASCII art
# Save as → 10_architecture.png
```

---

## ⚙️ Screenshot Settings

### macOS Shortcuts
- **Select Area**: `Cmd + Shift + 4`
- **Full Screen**: `Cmd + Shift + 3`
- **Window**: `Cmd + Shift + 4`, then `Space`

### Quality Settings
- **Terminal Font**: 24pt minimum
- **Browser Zoom**: 100% (Cmd+0)
- **Format**: PNG
- **Location**: Save to `presentation_assets/`

---

## ✅ Verification

After taking all screenshots:

```bash
cd presentation_assets
ls -1 *.png | wc -l
# Should show: 10-12 files

ls -lh *.png
# All files should be >100KB
```

---

## 🎯 Key Screenshots for Presentation

**Most Important (Must Have)**:
1. ✨ 01_cli_eval_run.png (Shows gate FAIL)
2. ✨ 05_run_detail.png (Gate result card)
3. ✨ 06_failed_case_transcript.png (LLM-judge failure)
4. ✨ 08_diff_viewer.png (SILENT_DRIFT detection)

**Important (Should Have)**:
5. 02_dashboard_homepage.png
6. 04_agent_detail.png
7. 07_diffs_list.png

**Nice to Have**:
8. 03_agents_list.png
9. 09_github_workflow.png
10. 10_architecture.png
11. 11_cli_help.png
12. 12_load_test.png

---

## 🔧 Troubleshooting

**Dashboard not loading?**
```bash
cd apps/dashboard
npm run dev
```

**API not responding?**
```bash
curl http://127.0.0.1:8000/health
# If fails, restart API server
```

**No demo data?**
```bash
docker exec redline_demo_postgres psql -U redline -d redline -c \
  "SELECT name FROM agents;"
# Should show 3 agents
```

---

## 📦 Final Deliverable

After screenshots are taken, you should have:

```
presentation_assets/
├── 01_cli_eval_run.png
├── 02_dashboard_homepage.png
├── 03_agents_list.png
├── 04_agent_detail.png
├── 05_run_detail.png
├── 06_failed_case_transcript.png
├── 07_diffs_list.png
├── 08_diff_viewer.png
├── 09_github_workflow.png
├── 10_architecture.png
├── 11_cli_help.png
└── 12_load_test.png (optional)
```

Ready to insert into PowerPoint!
