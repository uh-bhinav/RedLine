# Screenshot Capture Guide for Presentation

**Complete checklist for capturing all presentation visuals**

---

## Setup (Do This First)

```bash
# 1. Make sure all services are running
docker ps | grep -E "postgres|redis|redpanda"

# 2. API server running
curl http://127.0.0.1:8000/health

# 3. Dashboard running
# Open http://localhost:5173 in browser

# 4. Login with demo account
# Email: demo@redline.dev
# Password: DemoPass123!
```

---

## Screenshot 1: CLI - Eval Run with Gate Failure

### Steps:
```bash
cd /Users/abhinavgurkar/RedLine
source .venv/bin/activate
agentbench run --suite baseline
```

### What to Capture:
- **Full terminal output** showing:
  - "Running evaluation..." header
  - 3 test cases (case_001, case_002, case_003)
  - Pass/fail indicators (✅ ❌)
  - Final summary with pass rate
  - **GATE: FAIL** message
  - Gate failure reasons

### Save As:
`presentation_assets/01_cli_eval_run.png`

### How to Take:
1. Run the command above
2. Wait for completion (~40 seconds)
3. Scroll to show full output
4. Screenshot entire terminal window
5. Make sure terminal font is large (24pt minimum)

---

## Screenshot 2: Dashboard Homepage

### Steps:
1. Open browser: http://localhost:5173
2. Login with demo account (if not already)
3. You should land on homepage

### What to Capture:
- **Homepage showing**:
  - "RedLine Dashboard" header
  - Metric cards (Agents, Recent Runs, Gate Status, ARS)
  - 3 agents listed (rag-agent should show FAIL status)
  - Recent activity feed

### Save As:
`presentation_assets/02_dashboard_homepage.png`

### How to Take:
1. Full browser window (not just content)
2. Show URL bar (http://localhost:5173)
3. Make sure all 3 agents are visible
4. Zoom: 100% (Cmd+0 to reset)

---

## Screenshot 3: Agents List Page

### Steps:
1. Click "Agents" in sidebar
2. Navigate to: http://localhost:5173/agent

### What to Capture:
- **Agents list showing**:
  - All 3 agents (rag-agent, demo-support-agent, demo-research-agent)
  - Columns: Name, Description, Versions, Latest ARS, Gate Status
  - `rag-agent` should have red FAIL badge

### Save As:
`presentation_assets/03_agents_list.png`

### How to Take:
1. Full browser window
2. Make sure table is fully visible
3. Highlight the failing agent if possible

---

## Screenshot 4: Agent Detail Page (rag-agent)

### Steps:
1. Click on "rag-agent" row
2. Navigate to: http://localhost:5173/agent/{agent-id}

### What to Capture:
- **Agent detail page showing**:
  - Agent name header (rag-agent)
  - 2 versions (v1, v2)
  - Latest eval run summary with GATE: FAIL
  - Gate result card showing failure reasons
  - ARS score (should be < 0.85)

### Save As:
`presentation_assets/04_agent_detail.png`

### How to Take:
1. Full page (may need to scroll and stitch)
2. Focus on gate result card (most important)
3. Make sure failure reasons are visible

---

## Screenshot 5: Eval Run Detail Page

### Steps:
1. From agent detail page, click on latest eval run
2. Or navigate to: http://localhost:5173/runs/{run-id}
3. Use the run ID from the CLI output (starts with UUID)

### What to Capture:
- **Run detail page showing**:
  - Run ID header
  - Summary cards (Pass Rate, ARS, Gate Result, Cost)
  - **Gate Result Card** with:
    - ❌ GATE: FAIL
    - Failure reasons (pass rate, ARS below threshold)
  - Cases table with 3 rows (2 green ✅, 1 red ❌)

### Save As:
`presentation_assets/05_run_detail.png`

### How to Take:
1. Full page scroll capture
2. Make sure gate result card is prominent
3. Cases table must be visible

---

## Screenshot 6: Failed Case Transcript (Expanded)

### Steps:
1. On run detail page
2. Click on the FAILED case (case_003_multiturn - red ❌)
3. Row should expand to show transcript

### What to Capture:
- **Expanded case showing**:
  - Full conversation (User turn 1, Assistant turn 1, User turn 2, Assistant turn 2)
  - Tool calls (retrieve_documents)
  - Latency and cost per turn
  - Scorer results:
    - ✅ ContainsMatch
    - ✅ LatencyScorer
    - ✅ CostScorer
    - ❌ LLMJudgeScorer (FAILED)
  - Judge verdict explaining why it failed

### Save As:
`presentation_assets/06_failed_case_transcript.png`

### How to Take:
1. Expand the row fully
2. Scroll to show entire transcript
3. Make sure scorer breakdown is visible
4. LLM judge verdict must be readable

---

## Screenshot 7: Behavioral Diffs List

### Steps:
1. Click "Behavior Diffs" in sidebar
2. Navigate to: http://localhost:5173/diffs

### What to Capture:
- **Diffs list showing**:
  - Multiple diff cards
  - Each card showing:
    - Agent name
    - Versions compared (v1 → v2)
    - Classification badge (🟡 SILENT_DRIFT, 🔵 EXPECTED_CHANGE, etc.)
    - Mean similarity score
    - Created date

### Save As:
`presentation_assets/07_diffs_list.png`

### How to Take:
1. Full page showing 2-3 diff cards
2. Make sure SILENT_DRIFT badge is visible (yellow)
3. Similarity scores should be readable

---

## Screenshot 8: Behavioral Diff Viewer (Detail)

### Steps:
1. Click on a diff card with "SILENT_DRIFT" classification
2. Opens diff viewer page: http://localhost:5173/diffs/{diff-id}

### What to Capture:
- **Diff viewer showing**:
  - Header with classification: 🟡 SILENT_DRIFT
  - Mean similarity score (e.g., 0.68)
  - Comparison table:
    - Case Key column
    - Similarity column (with color coding)
    - Version A Response column
    - Version B Response column
  - Side-by-side text comparison showing how responses changed

### Save As:
`presentation_assets/08_diff_viewer.png`

### How to Take:
1. Full page capture
2. Show at least 2-3 cases in comparison table
3. Make sure text differences are visible
4. Color-coded similarity scores must be clear

---

## Screenshot 9: GitHub Actions Workflow File

### Steps:
1. Open in IDE or browser: `.github/workflows/agentbench-check.yml`
2. Show the full YAML file

### What to Capture:
- **Workflow YAML showing**:
  - `name: AgentBench Reliability Check`
  - `on: pull_request`
  - Steps including:
    - `agentbench login`
    - `agentbench ci-check --agent rag-agent --suite baseline`

### Save As:
`presentation_assets/09_github_workflow.png`

### How to Take:
1. Open file in VSCode or text editor
2. Increase font size (readable from distance)
3. Syntax highlighting preferred
4. Show relevant section (steps 25-50)

---

## Screenshot 10: Architecture Diagram

### Option A: Use Existing ASCII Art
Convert the ASCII diagram from PRESENTATION_SLIDES.md to a visual

### Option B: Create in diagrams.net
1. Go to: https://app.diagrams.net/
2. Create diagram showing:
   ```
   Developer → GitHub Actions → RedLine API → 
   Redpanda Queue → Eval Worker → PostgreSQL → 
   Gate Engine → PASS/FAIL
   ```

### Save As:
`presentation_assets/10_architecture.png`

---

## Screenshot 11: Terminal - agentbench --help

### Steps:
```bash
agentbench --help
```

### What to Capture:
- Full help output showing all commands
- Nicely formatted with Typer CLI output

### Save As:
`presentation_assets/11_cli_help.png`

---

## Screenshot 12: Load Test Results (Optional)

### Steps:
1. Navigate to: http://localhost:5173/load-tests
2. Click on a load test run

### What to Capture:
- Load test report showing:
  - Total requests, error rate, throughput
  - Latency distribution (p50, p95, p99)
  - Cost breakdown (per request, per hour)

### Save As:
`presentation_assets/12_load_test.png`

---

## Verification Checklist

Before you finish, verify you have:

```
✅ 01_cli_eval_run.png          (Terminal output)
✅ 02_dashboard_homepage.png    (Main dashboard)
✅ 03_agents_list.png           (Agents table)
✅ 04_agent_detail.png          (rag-agent detail)
✅ 05_run_detail.png            (Run with gate FAIL)
✅ 06_failed_case_transcript.png (Expanded case)
✅ 07_diffs_list.png            (Behavioral diffs)
✅ 08_diff_viewer.png           (Diff detail)
✅ 09_github_workflow.png       (YAML file)
✅ 10_architecture.png          (Diagram)
✅ 11_cli_help.png              (CLI help)
✅ 12_load_test.png             (Optional)
```

---

## Screenshot Settings

### For Best Quality:

**Terminal:**
- Font: Menlo, 24pt
- Theme: Dark or Solarized
- Window: Full screen
- Format: PNG

**Browser:**
- Zoom: 100% (Cmd+0)
- Window: Maximized (not full screen - show chrome)
- Hide bookmarks bar (Cmd+Shift+B)
- Format: PNG
- DPI: 2x (Retina)

**Tools:**
- macOS: Cmd+Shift+4 (select area) or Cmd+Shift+3 (full screen)
- Save to Desktop first, then move to `presentation_assets/`

---

## After Taking Screenshots

Run this to verify all images:
```bash
cd /Users/abhinavgurkar/RedLine/presentation_assets
ls -lh *.png
```

You should see 11-12 PNG files, each >100KB.

---

## Automated Screenshot Script (macOS)

Save this as `take_screenshots.sh`:

```bash
#!/bin/bash
echo "Screenshot Guide"
echo "================"
echo ""
echo "Open these URLs one by one and take screenshots:"
echo ""
echo "1. Terminal: agentbench run --suite baseline"
echo "2. http://localhost:5173 (homepage)"
echo "3. http://localhost:5173/agent (agents list)"
echo "4. Click rag-agent (agent detail)"
echo "5. Click latest run (run detail)"
echo "6. Click failed case (transcript)"
echo "7. http://localhost:5173/diffs (diffs list)"
echo "8. Click SILENT_DRIFT diff (diff viewer)"
echo ""
echo "Press Enter after each screenshot..."
read -p "Ready? Press Enter to continue"

# Open URLs
open http://localhost:5173
sleep 2
open http://localhost:5173/agent
sleep 2
open http://localhost:5173/diffs

echo ""
echo "Screenshots should be saved to:"
echo "~/Desktop/presentation_assets/"
echo ""
echo "Move them to:"
echo "/Users/abhinavgurkar/RedLine/presentation_assets/"
```

Run with:
```bash
chmod +x take_screenshots.sh
./take_screenshots.sh
```
