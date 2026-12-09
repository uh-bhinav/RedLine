#!/bin/bash

# Screenshot Helper Script for RedLine Presentation
# This script opens all necessary URLs and guides you through taking screenshots

set -e

ASSETS_DIR="/Users/abhinavgurkar/RedLine/presentation_assets"

echo "╔══════════════════════════════════════════════════════╗"
echo "║   RedLine Presentation Screenshot Helper            ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""
echo "This script will help you take all 12 screenshots needed"
echo "for the presentation."
echo ""
echo "Make sure:"
echo "  ✅ Docker containers are running"
echo "  ✅ API server is running (port 8000)"
echo "  ✅ Dashboard is running (port 5173)"
echo ""
read -p "Press Enter to continue..."

# Function to pause and wait
function pause() {
    echo ""
    echo "📸 $1"
    echo "   Save as: $2"
    echo ""
    read -p "Press Enter after taking the screenshot..."
    echo ""
}

# Create assets directory
mkdir -p "$ASSETS_DIR"
echo "✅ Created assets directory: $ASSETS_DIR"
echo ""

# Screenshot 1: CLI Help
echo "════════════════════════════════════════════════════════"
echo "Screenshot 1: CLI Help"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Run this command in a NEW terminal window:"
echo ""
echo "  cd /Users/abhinavgurkar/RedLine"
echo "  source .venv/bin/activate"
echo "  agentbench --help"
echo ""
pause "Take screenshot of terminal showing help output" "11_cli_help.png"

# Screenshot 2: CLI Eval Run
echo "════════════════════════════════════════════════════════"
echo "Screenshot 2: CLI Eval Run"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Run this command in terminal:"
echo ""
echo "  agentbench run --suite baseline"
echo ""
echo "⏱️  This takes ~40 seconds. Wait for completion."
echo ""
pause "Take screenshot showing full output with GATE: FAIL" "01_cli_eval_run.png"

# Screenshot 3: Dashboard Homepage
echo "════════════════════════════════════════════════════════"
echo "Screenshot 3: Dashboard Homepage"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Opening dashboard homepage..."
open "http://localhost:5173" 2>/dev/null || {
    echo "⚠️  Could not auto-open browser"
    echo "   Manually open: http://localhost:5173"
}
echo ""
echo "What to capture:"
echo "  - Full browser window (including URL bar)"
echo "  - All 4 metric cards"
echo "  - 3 agents visible"
echo "  - Recent activity feed"
echo ""
pause "Take screenshot of homepage" "02_dashboard_homepage.png"

# Screenshot 4: Agents List
echo "════════════════════════════════════════════════════════"
echo "Screenshot 4: Agents List"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Opening agents list..."
open "http://localhost:5173/agent" 2>/dev/null || {
    echo "⚠️  Could not auto-open browser"
    echo "   Manually navigate to: Sidebar → Agents"
}
echo ""
echo "What to capture:"
echo "  - Full agents table"
echo "  - All columns visible"
echo "  - rag-agent with FAIL status highlighted"
echo ""
pause "Take screenshot of agents list" "03_agents_list.png"

# Screenshot 5: Agent Detail
echo "════════════════════════════════════════════════════════"
echo "Screenshot 5: Agent Detail Page"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Steps:"
echo "  1. Click on 'rag-agent' row in the table"
echo "  2. Agent detail page will open"
echo ""
echo "What to capture:"
echo "  - Agent name header"
echo "  - 2 versions (v1, v2)"
echo "  - Latest eval run with GATE: FAIL"
echo "  - Gate result card showing failure reasons"
echo ""
pause "Take screenshot of agent detail page" "04_agent_detail.png"

# Screenshot 6: Run Detail
echo "════════════════════════════════════════════════════════"
echo "Screenshot 6: Eval Run Detail Page"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Steps:"
echo "  1. Click on the latest eval run (from agent detail page)"
echo "  2. Run detail page will open"
echo ""
echo "What to capture:"
echo "  - Summary cards (Pass Rate, ARS, Gate, Cost)"
echo "  - Gate result card with ❌ FAIL"
echo "  - Cases table (3 rows: 2 green, 1 red)"
echo ""
pause "Take screenshot of run detail page" "05_run_detail.png"

# Screenshot 7: Failed Case Transcript
echo "════════════════════════════════════════════════════════"
echo "Screenshot 7: Failed Case Transcript (Expanded)"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Steps:"
echo "  1. On run detail page, find the FAILED case (red ❌)"
echo "  2. Click on the row to expand it"
echo "  3. Full transcript will appear"
echo ""
echo "What to capture:"
echo "  - Full conversation (both turns)"
echo "  - Tool calls"
echo "  - Scorer breakdown"
echo "  - ❌ LLMJudgeScorer failure reason"
echo ""
pause "Take screenshot of expanded failed case" "06_failed_case_transcript.png"

# Screenshot 8: Behavioral Diffs List
echo "════════════════════════════════════════════════════════"
echo "Screenshot 8: Behavioral Diffs List"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Opening behavioral diffs..."
open "http://localhost:5173/diffs" 2>/dev/null || {
    echo "⚠️  Could not auto-open browser"
    echo "   Manually navigate to: Sidebar → Behavior Diffs"
}
echo ""
echo "What to capture:"
echo "  - 2-3 diff cards"
echo "  - 🟡 SILENT_DRIFT badge visible"
echo "  - Similarity scores"
echo "  - Versions compared (v1 → v2)"
echo ""
pause "Take screenshot of diffs list" "07_diffs_list.png"

# Screenshot 9: Diff Viewer Detail
echo "════════════════════════════════════════════════════════"
echo "Screenshot 9: Behavioral Diff Viewer (Detail)"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Steps:"
echo "  1. Click on a diff card with 🟡 SILENT_DRIFT"
echo "  2. Diff viewer page will open"
echo ""
echo "What to capture:"
echo "  - Header with SILENT_DRIFT classification"
echo "  - Mean similarity score"
echo "  - Comparison table (at least 2-3 rows)"
echo "  - Side-by-side text differences"
echo ""
pause "Take screenshot of diff viewer detail" "08_diff_viewer.png"

# Screenshot 10: GitHub Workflow
echo "════════════════════════════════════════════════════════"
echo "Screenshot 10: GitHub Actions Workflow File"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Opening workflow file in VSCode..."
code ".github/workflows/agentbench-check.yml" 2>/dev/null || {
    echo "⚠️  Could not auto-open VSCode"
    echo "   Manually open: .github/workflows/agentbench-check.yml"
}
echo ""
echo "What to capture:"
echo "  - Workflow name"
echo "  - on: pull_request trigger"
echo "  - agentbench ci-check step"
echo "  - Syntax highlighting visible"
echo ""
pause "Take screenshot of YAML file in editor" "09_github_workflow.png"

# Screenshot 11: Load Tests (Optional)
echo "════════════════════════════════════════════════════════"
echo "Screenshot 11: Load Tests (Optional)"
echo "════════════════════════════════════════════════════════"
echo ""
echo "Opening load tests..."
open "http://localhost:5173/load-tests" 2>/dev/null || {
    echo "⚠️  Could not auto-open browser"
    echo "   Manually navigate to: Sidebar → Load Tests"
}
echo ""
echo "If load tests exist:"
echo "  - Click on a load test run"
echo "  - Capture report with latency chart and cost breakdown"
echo ""
read -p "Skip this screenshot? (y/n): " skip
if [ "$skip" != "y" ]; then
    pause "Take screenshot of load test report" "12_load_test.png"
fi

# Architecture Diagram Note
echo ""
echo "════════════════════════════════════════════════════════"
echo "Screenshot 12: Architecture Diagram"
echo "════════════════════════════════════════════════════════"
echo ""
echo "⚠️  This requires manual creation"
echo ""
echo "Option 1: Convert ASCII art from PRESENTATION_SLIDES.md"
echo "Option 2: Create in diagrams.net: https://app.diagrams.net/"
echo ""
echo "Components to show:"
echo "  Developer → GitHub Actions → RedLine API →"
echo "  Redpanda → Eval Worker → PostgreSQL →"
echo "  Gate Engine → PASS/FAIL"
echo ""
pause "Create and save architecture diagram" "10_architecture.png"

# Completion
echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║   ✅ Screenshot Session Complete!                    ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""
echo "Verify your screenshots:"
echo ""
echo "  cd $ASSETS_DIR"
echo "  ls -lh *.png"
echo ""
echo "You should have 10-12 PNG files."
echo ""
echo "Next steps:"
echo "  1. Review all screenshots for quality"
echo "  2. Rename files if needed to match guide"
echo "  3. Use in PowerPoint presentation"
echo ""
echo "Files location: $ASSETS_DIR"
echo ""
