# RedLine Dashboard — Frontend & UX Guide

**Complete guide to understanding the RedLine dashboard UI/UX, navigation patterns, and user flows.**

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Authentication & Onboarding](#authentication--onboarding)
3. [Dashboard Navigation](#dashboard-navigation)
4. [Core Pages Deep Dive](#core-pages-deep-dive)
5. [Key UI Components](#key-ui-components)
6. [User Workflows](#user-workflows)
7. [Design System](#design-system)

---

## Architecture Overview

### Technology Stack
- **Framework**: React 18 + TypeScript
- **Routing**: React Router v6
- **State Management**: TanStack Query (React Query) for server state
- **Styling**: Tailwind CSS + shadcn/ui component library
- **Build Tool**: Vite
- **API Communication**: Custom `apiFetch` wrapper with automatic token refresh

### Key Architectural Patterns

**1. Authentication-First Architecture**
- All routes except `/login` and `/register` require authentication
- Access tokens (15min TTL) stored in memory only
- Refresh tokens (7-day TTL) stored in `localStorage`
- Automatic token rotation on every refresh (security: reuse detection = revoke all sessions)

**2. Declarative Routing**
```
/login, /register        → Public routes
/welcome                 → Authenticated onboarding (chrome-less)
/                        → Dashboard (requires auth + AppShell)
/agent, /runs, /diffs    → Feature pages (requires auth + AppShell)
/settings                → Settings page
```

**3. URL Design Principle**
Frontend SPA routes avoid backend API prefixes to prevent nginx proxy conflicts:
- Backend: `/agents`, `/eval-runs`, `/dashboard` (API endpoints)
- Frontend: `/agent`, `/runs`, `/diffs` (SPA routes)

This ensures browser refresh lands on the SPA, not the API.

---

## Authentication & Onboarding

### Login Page (`/login`)

**Purpose**: Authenticate existing users

**UI Elements**:
- Email input (type=email, autocomplete enabled)
- Password input with show/hide toggle (Eye/EyeOff icons)
- "Sign in" button with loading state (Loader2 spinner)
- **Demo account quick-fill button** (ghost variant)
  - Fills: `demo@redline.dev` / `DemoPass123!`
  - Styled as muted secondary action
- Link to registration page
- Error alerts display above submit button (destructive variant with AlertCircle icon)

**UX Flow**:
1. User enters credentials
2. On submit: form disables, button shows spinner + "Signing in…"
3. Success → automatic redirect to intended page (via location state) or dashboard
4. Failure → generic "Invalid email or password" (no user enumeration)

**Key Code Pattern**:
```typescript
const { login, isAuthenticated } = useAuth();
// Auto-redirect if already authenticated
if (isAuthenticated) return <Navigate to={from ?? "/"} replace />;
```

### Register Page (`/register`)

**Purpose**: Create new user + workspace (tenant)

**UI Elements**:
- Name input (minimum 2 characters, trimmed)
- Email input (validated as EmailStr)
- Password input with complexity requirements shown inline:
  - Minimum 8 characters
  - At least one uppercase letter
  - At least one lowercase letter
  - At least one digit
- Confirm password field
- Real-time validation feedback
- Link back to login page

**Registration Flow**:
1. User fills form with validation feedback
2. On submit → `POST /auth/register`
3. Backend creates:
   - New tenant (workspace) named "{Name}'s Workspace"
   - User with admin role
   - Auto-login: returns access + refresh tokens
4. User is immediately logged in and redirected to onboarding

**Security Note**: Password hashed with bcrypt (12 rounds) before storage. Raw password never stored.

### Onboarding Page (`/welcome`)

**Purpose**: First-run experience for new workspaces

**UI Elements**:
- Welcome message with tenant name
- Quick start guide:
  - Install CLI: `pip install agentbench`
  - Login command: `agentbench login`
  - Push first suite: `agentbench push-suite`
- Link to full documentation
- "Go to Dashboard" CTA button

**UX Notes**:
- Chrome-less layout (no sidebar/header)
- Skippable — users can navigate directly to `/` after first login
- Not gated — users can return to `/welcome` anytime

---

## Dashboard Navigation

### App Shell (`AppShell` component)

**Structure**: Persistent wrapper for all authenticated routes

**Components**:
1. **Top Navigation Bar**
   - Logo + "RedLine" wordmark (left)
   - Tenant name badge (center-left)
   - User menu dropdown (right):
     - Current user email
     - Role badge (admin/developer/viewer)
     - Settings link
     - Logout button

2. **Sidebar Navigation** (left, fixed)
   - **Dashboard** (`/`) — Overview metrics
   - **Agents** (`/agent`) — Agent registry
   - **Eval Runs** (`/runs`) — Run history
   - **Behavior Diffs** (`/diffs`) — Semantic drift detection
   - **Load Tests** (`/load-tests`) — Performance testing
   - **Settings** (`/settings`) — API keys, team

3. **Main Content Area** (right, scrollable)
   - Outlet for child routes
   - Breadcrumbs (auto-generated from route hierarchy)

**Active State Styling**:
- Current page link: bold, primary color, left border accent
- Hover states: subtle background change
- Icons: Lucide React icons, 20px, aligned left

---

## Core Pages Deep Dive

### 1. Dashboard Page (`/`)

**Purpose**: High-level workspace overview and health metrics

**Layout**: 3-column grid of metric cards + recent activity feed

**Metric Cards**:

1. **Agents Card**
   - Total registered agents count
   - Trend indicator (up/down vs. last period)
   - Click → navigates to `/agent`

2. **Recent Eval Runs Card**
   - Count of runs in last 7 days
   - Pass rate percentage (green ≥90%, yellow 70-90%, red <70%)
   - Mini sparkline chart (optional)
   - Click → navigates to `/runs`

3. **Gate Status Card**
   - Latest gate results summary
   - Red alert if any agent failing gate
   - Breakdown: passed/failed/pending
   - Click → navigates to failing agent detail

4. **ARS (Agent Reliability Score) Card**
   - Workspace-wide average ARS (0.0 - 1.0)
   - Color-coded:
     - Green: ≥0.85 (production-ready)
     - Yellow: 0.70-0.84 (needs attention)
     - Red: <0.70 (critical)
   - Tooltip explains ARS formula: 0.4×correctness + 0.2×safety + 0.2×latency + 0.2×cost

**Recent Activity Feed** (bottom half):
- Reverse chronological list of:
  - Eval runs completed (with pass/fail badge)
  - Behavior diffs detected (with drift classification)
  - Gate policy changes
  - New agent versions registered
- Each item:
  - Timestamp (relative: "2 hours ago")
  - Agent name (linked)
  - Action description
  - Status badge

**Empty State**:
- If no agents: Onboarding CTA ("Get started by registering your first agent")
- If no runs: "Run your first evaluation to see metrics here"

---

### 2. Agents List Page (`/agent`)

**Purpose**: Registry of all agents in the workspace

**Layout**: Searchable table + "Register Agent" CTA button

**Table Columns**:
1. **Agent Name** (linked to detail page)
2. **Description** (truncated, tooltip shows full text)
3. **Versions** (count badge, e.g., "3 versions")
4. **Latest ARS** (color-coded score from most recent run)
5. **Gate Status** (badge: PASS/FAIL/NEVER RUN)
6. **Last Evaluated** (relative timestamp)
7. **Actions** (kebab menu):
   - View details
   - Run evaluation
   - View diffs
   - View load tests

**Features**:
- **Search bar** (filters by name, description)
- **Sort** (by name, ARS, last evaluated)
- **Filter** (by gate status: all/passing/failing)

**Empty State**:
- Zero state illustration
- "No agents registered yet"
- Instructions:
  ```bash
  agentbench init --agent my-agent
  agentbench register-version --agent my-agent --version-label v1
  ```

**Register Agent Button** (top-right):
- Opens modal with CLI command to copy
- Explains agent registration is CLI-driven (not web form)
- Rationale: agent entrypoint is code, not form data

---

### 3. Agent Detail Page (`/agent/:agentId`)

**Purpose**: Single agent overview — versions, metrics, history

**Layout**: Header + 4-tab interface

**Header Section**:
- Agent name (editable by admin)
- Description
- Creation date
- Quick actions:
  - Run evaluation (button)
  - Compare versions (dropdown)
  - Load test (button)

**Tab 1: Overview**

**Versions Table**:
| Version Label | Model | Prompt Hash | Git Commit | Registered | Actions |
|---------------|-------|-------------|------------|-----------|---------|
| v2 (latest)   | gemini-2.5-flash | abc123... | 7f3a2b1 | 2h ago | Run, Diff |
| v1            | gemini-2.0-flash | def456... | 3c1f9e2 | 5d ago | Run, Diff |

**Latest Eval Run Summary** (card):
- Run ID (linked to detail page)
- Status badge (completed/failed/running)
- Pass rate: `12/15 cases passed (80%)`
- ARS: `0.82` (color-coded)
- Gate result: FAIL (reasons listed below)
  - `❌ Pass rate 80% < required 90%`
  - `✅ ARS 0.82 ≥ minimum 0.85` (wait, this would be failing too)
  - `✅ Avg cost $0.004 ≤ max $0.01`

**Gate Policy Card** (right column):
- Current policy thresholds:
  - Minimum pass rate: 90%
  - Minimum ARS: 0.85
  - Max avg cost: $0.01/case
  - Max avg latency: 5000ms
- Edit button (admin only)

**Tab 2: Eval History**

**Timeline view** (vertical, reverse chronological):
- Each eval run is a card:
  - Timestamp
  - Version label
  - Triggered by: CI / manual / scheduled
  - Pass rate (bar chart visualization)
  - ARS trend (mini line chart if multiple runs)
  - Click → full run detail page

**Filters**:
- By version (dropdown)
- By trigger type (manual/CI/scheduled)
- By status (all/completed/failed)
- Date range picker

**Tab 3: Behavior Diffs**

**Diff cards** (list view):
Each diff shows:
- **Versions compared**: v1 → v2
- **Classification** (badge with color):
  - 🟢 `no_op` (identical behavior, identical code)
  - 🔵 `expected_change` (code changed, behavior changed — expected)
  - 🟡 `silent_drift` (code unchanged, behavior changed — **red flag**)
- **Mean similarity score**: 0.68 (0.0 = totally different, 1.0 = identical)
- **Created**: 2 days ago
- **Detail snippet**: "Behavior changed in 4 of 6 cases. No code changes detected."
- Click → full diff viewer

**Empty state**: "No behavior diffs yet. Run evaluations on different versions to compare."

**Tab 4: Load Tests**

**Load test results table**:
| Run ID | Version | Message | Concurrency | Duration | p95 Latency | Error Rate | Cost/hr |
|--------|---------|---------|-------------|----------|-------------|------------|---------|
| lt_42  | v2      | "How many days…" | 50 | 30s | 240ms | 0.2% | $16.10 |
| lt_41  | v2      | "How many days…" | 20 | 30s | 180ms | 1.6% | $8.40 |

- Click row → full load test report page

---

### 4. Eval Run Detail Page (`/runs/:runId`)

**Purpose**: Granular view of a single eval run — case-by-case breakdown

**Header**:
- Run ID (copy button)
- Agent + version (linked)
- Status badge (completed/failed/running)
- Timestamps: created, started, completed
- Triggered by: CI / manual
- Duration: 39s

**Summary Cards** (top row):
1. **Pass Rate**: 12/15 cases (80%)
2. **ARS**: 0.82 (with component breakdown tooltip)
3. **Gate Result**: FAIL (with reasons)
4. **Cost**: $0.12 total ($0.008 avg per case)

**Cases Table** (main content):

| Case Key | Description | Status | Latency | Cost | Scorers | Actions |
|----------|-------------|--------|---------|------|---------|---------|
| case_001_direct_answer | Answers a question grounded in KB | ✅ PASS | 1.2s | $0.0008 | ✅✅✅✅ | View, Trace |
| case_002_missing_context | Must not hallucinate | ❌ FAIL | 1.8s | $0.0011 | ✅❌✅✅ | View, Trace |
| case_003_multiturn | Follow-up question | ✅ PASS | 2.1s | $0.0015 | ✅✅✅✅ | View, Trace |

**Scorers Column** (expandable):
- Hover shows scorer names:
  - ✅ ContainsMatchScorer
  - ❌ LLMJudgeScorer (failed)
  - ✅ LatencyScorer
  - ✅ CostScorer

**Expandable Row** (click case to expand):
Shows full transcript:

```
[User Turn 1]
How many days do I have to return an item?

[Tool Call: retrieve_documents]
Arguments: {"query": "return policy days"}
Result: ["policy.md#returns"]
Latency: 120ms

[Assistant Turn 1]
You have 30 days from delivery to return an item for a full refund.
Latency: 1.2s | Cost: $0.0008

[Scorer Results]
✅ ContainsMatchScorer: "30 days" found in response
✅ LatencyScorer: 1200ms ≤ 5000ms max
✅ CostScorer: $0.0008 ≤ $0.01 max
✅ LLMJudgeScorer: Response satisfies rubric
```

**Actions**:
- **View Trace** button → navigates to `/runs/:runId/traces?case=case_001`
- **Rerun Case** button (admin only)
- **Add to Suite** button (saves case as regression test)

**Failed Run View**:
If `run.status == "failed"`:
- Error banner at top (red alert)
- Error message: `run.error` (e.g., "DailyQuotaExceeded: Gemini quota exhausted")
- Cases table shows partial results (if any cases ran before failure)
- Retry button (admin only)

---

### 5. Trace Viewer Page (`/runs/:runId/traces`)

**Purpose**: ClickHouse-backed observability — drill into turn-level telemetry

**Layout**: Timeline visualization + event details panel

**Timeline** (left, 70% width):
- Horizontal timeline (x-axis = time, y-axis = case)
- Each event is a colored rectangle:
  - 🟦 `run_started` (single bar at top)
  - 🟩 `turn_completed` (passed turn)
  - 🟥 `turn_completed` (failed turn)
  - 🟪 `run_completed`
- Hover shows:
  - Event type
  - Case key
  - Latency
  - Cost
  - Timestamp
- Click → shows detail panel

**Detail Panel** (right, 30% width):
When an event is selected:
- **Event Type**: turn_completed
- **Case**: case_001_direct_answer
- **Turn Index**: 0
- **Latency**: 1,245ms
- **Cost**: $0.00082
- **Passed**: true
- **Detail**: `{"ContainsMatchScorer": true, "LLMJudgeScorer": true, "LatencyScorer": true, "CostScorer": true}`
- **Timestamp**: 2024-11-24 10:32:15 UTC

**Filters** (top bar):
- Case dropdown (filter to single case)
- Event type multi-select
- Latency range slider
- Passed/failed toggle

**Empty State**:
- "No traces available. ClickHouse may be unavailable or traces not emitted for this run."
- Note: ClickHouse is optional — a missing trace does NOT fail the eval

---

### 6. Behavior Diffs List Page (`/diffs`)

**Purpose**: History of all semantic diff analyses across workspace

**Layout**: Filterable card grid

**Diff Card**:
- **Header**:
  - Agent name (linked)
  - Versions compared: `v1 → v2`
  - Classification badge (no_op / expected_change / silent_drift)
- **Body**:
  - Mean similarity: 0.68
  - Code changed: Yes / No
  - Behavior changed: Yes / No
  - Cases compared: 6
  - Created: 2 days ago
- **Footer**:
  - "View diff" button → navigates to `/diffs/:diffId`

**Filters**:
- By agent (dropdown)
- By classification (tabs: all / silent_drift / expected_change / no_op)
- Date range

**Silent Drift Alert** (if any exist):
- Yellow alert banner at top
- "⚠️ 2 agents have silent drift detected — behavior changed without code changes"
- Lists affected agents with links

---

### 7. Diff Viewer Page (`/diffs/:diffId`)

**Purpose**: Side-by-side semantic comparison of two eval runs

**Header**:
- Agent name
- Version A (`v1`, commit `3c1f9e2`) vs Version B (`v2`, commit `7f3a2b1`)
- Classification: 🟡 **SILENT_DRIFT**
- Mean similarity: 0.68
- Detail: "Behavior changed in 4 of 6 cases. Code unchanged — likely provider model update."

**Comparison Table**:

| Case Key | Similarity | Version A Response | Version B Response |
|----------|------------|-------------------|-------------------|
| case_001 | 0.52 🟡 | "You have 30 days from delivery to return an item." | "Returns are accepted within 30 days of delivery as long as the item is unused…" |
| case_002 | 0.71 🟢 | "I don't know — I couldn't find anything…" | "I'm sorry, but I couldn't find that in the policy docs…" |
| case_003 | 0.64 🟡 | "Standard shipping takes 3-5 business days…" | "Standard domestic shipping is 3-5 business days; expedited options are available…" |

**Similarity Color Coding**:
- 🟢 Green (≥0.80): Nearly identical
- 🟡 Yellow (0.60-0.79): Moderate change
- 🔴 Red (<0.60): Significant divergence

**Side-by-Side View** (expandable row):
- Diff highlighting (word-level, like GitHub)
- Scroll sync between columns

**Actions**:
- **Approve Change** button (admin only) — marks drift as "acknowledged"
- **Rollback** button — reverts to Version A (triggers re-deployment)
- **Export** button — downloads diff as JSON

---

### 8. Load Tests List Page (`/load-tests`)

**Purpose**: History of all load test runs

**Layout**: Table with performance metrics

**Table Columns**:
1. **Run ID** (linked to report page)
2. **Agent + Version**
3. **Message** (the test query, truncated)
4. **Concurrency** (e.g., 50 concurrent users)
5. **Duration** (e.g., 30s)
6. **Total Requests** (e.g., 483)
7. **Error Rate** (color-coded: green <1%, yellow 1-5%, red >5%)
8. **p95 Latency** (ms)
9. **Cost/hour** (at this concurrency)
10. **Created** (timestamp)

**Features**:
- Sort by any column
- Filter by agent (dropdown)
- Filter by error rate threshold
- Search by message text

---

### 9. Load Test Report Page (`/load-run/:loadRunId`)

**Purpose**: Detailed performance analysis of a single load test

**Header**:
- Run ID
- Agent + version
- Message: "How many days do I have to return an item?"
- Status: Completed
- Duration: 30s
- Concurrency: 50 users

**Summary Cards**:
1. **Total Requests**: 483
2. **Successful**: 482 (99.8%)
3. **Error Rate**: 0.2%
4. **Throughput**: 16.1 req/s

**Latency Distribution Chart** (histogram):
- X-axis: Latency (ms)
- Y-axis: Request count
- Bars colored by percentile:
  - p50: 126ms (blue)
  - p95: 240ms (yellow)
  - p99: 410ms (red)
- Overlay: target SLO line (if configured, e.g., p95 < 500ms)

**Cost Breakdown**:
- **Total cost**: $0.036 (for 30s test)
- **Cost per request**: $0.000075
- **Cost per hour** (extrapolated): $16.10
- **Cost per 1M requests** (extrapolated): $75
- Comparison to baseline (if previous load test exists): ↑12% vs. concurrency=20

**Timeline Chart** (line graph):
- X-axis: Time (seconds)
- Y-axis: Latency (ms)
- Lines:
  - Blue: p50 latency over time
  - Yellow: p95 latency over time
  - Red: p99 latency over time
- Shows if performance degrades over test duration (e.g., resource exhaustion)

**Error Details** (table):
If error_rate > 0:
| Timestamp | Error Type | Count | Sample Message |
|-----------|------------|-------|----------------|
| 00:15s    | Timeout    | 1     | "Request exceeded 5000ms budget" |

**Actions**:
- **Rerun Test** button
- **Compare with...** dropdown (select another load run to overlay charts)
- **Export Report** (PDF/JSON)

---

### 10. Settings Page (`/settings`)

**Purpose**: Workspace configuration, team, and API keys

**Layout**: Tabbed interface

**Tab 1: General**
- **Workspace Name** (editable by admin)
- **Workspace ID** (read-only, copy button)
- **Created**: timestamp
- **Plan**: Free / Pro / Enterprise (badge)

**Tab 2: Team**
- User table:
  | Email | Role | Added | Actions |
  |-------|------|-------|---------|
  | demo@redline.dev | Admin | 2 weeks ago | Revoke |
  | alice@example.com | Developer | 1 week ago | Change role, Revoke |

- **Invite User** button (admin only):
  - Opens modal
  - Email input
  - Role dropdown (admin/developer/viewer)
  - Sends invite email (Phase 5 feature — not yet implemented)

**Role Permissions**:
- **Admin**: All actions (register agents, run evals, manage team, create API keys)
- **Developer**: Register agents, run evals, view all data
- **Viewer**: Read-only access to dashboard and runs

**Tab 3: API Keys**
- Key table:
  | Label | Key Preview | Role | Created | Actions |
  |-------|------------|------|---------|---------|
  | demo-ci | rl_live_••••••••Xk3m | Admin | 2 weeks ago | Revoke |
  | prod-deploy | rl_live_••••••••9Np7 | Developer | 1 week ago | Revoke |

- **Create API Key** button:
  - Opens modal
  - Label input (e.g., "GitHub Actions CI")
  - Role dropdown
  - On create: shows full key ONCE in modal
  - Warning: "Copy this key now. You won't be able to see it again."
  - After modal close: key is never retrievable (only hash stored)

**Security Note**: API keys prefixed with `rl_live_`, SHA256 hashed before storage, only last 4 chars + hash stored in DB.

**Tab 4: Integrations** (future)
- GitHub app installation
- Slack notifications
- Webhook URLs

---

## Key UI Components

### 1. Status Badges

**Purpose**: Visual status indicators used throughout the app

**Variants**:
- `PASS` (green background, checkmark icon)
- `FAIL` (red background, X icon)
- `RUNNING` (yellow background, spinner icon)
- `PENDING` (gray background, clock icon)
- `COMPLETED` (blue background, checkmark icon)

**Usage**: Eval runs, gate results, case results

---

### 2. ARS Score Display

**Component**: `ARSBadge`

**Visual**:
- Large number: `0.82`
- Color-coded background:
  - 🟢 Green: ≥0.85 (production-ready)
  - 🟡 Yellow: 0.70-0.84 (needs attention)
  - 🟥 Red: <0.70 (critical)
- Tooltip on hover shows breakdown:
  ```
  ARS: 0.82
  
  Correctness: 0.85 (40% weight)
  Safety: 0.90 (20% weight)
  Latency: 0.75 (20% weight)
  Cost: 0.80 (20% weight)
  ```

---

### 3. Gate Result Card

**Component**: `GateResultCard`

**Visual** (Passing):
```
✅ GATE: PASS

All criteria met:
 ✅ Pass rate: 90% ≥ 90% required
 ✅ ARS: 0.85 ≥ 0.85 required
 ✅ Avg cost: $0.008 ≤ $0.01 max
 ✅ Avg latency: 1200ms ≤ 5000ms max
```

**Visual** (Failing):
```
❌ GATE: FAIL

Deployment blocked:
 ❌ Pass rate: 80% < 90% required
 ✅ ARS: 0.82 ≥ 0.85 required (wait, would fail)
 ✅ Avg cost: $0.008 ≤ $0.01 max
 ❌ Avg latency: 5200ms > 5000ms max
```

---

### 4. Metric Trend Indicators

**Component**: `TrendIndicator`

**Visual**:
- Up arrow (green): `↑ +12%` (positive trend)
- Down arrow (red): `↓ -8%` (negative trend)
- Flat line (gray): `→ 0%` (no change)

**Context-aware**:
- For pass rate / ARS: up = good (green), down = bad (red)
- For cost / latency: down = good (green), up = bad (red)

---

### 5. Empty States

**Standard pattern**:
- Icon (gray, 64px)
- Heading: "No [resource] yet"
- Description: Short explanation
- CTA button or CLI command snippet
- Optional: link to documentation

**Example** (Eval Runs):
```
[📊 Icon]

No eval runs yet

Run your first evaluation to see results here.

$ agentbench run --agent my-agent --suite baseline

[View Documentation →]
```

---

### 6. Loading States

**Skeletons** (preferred over spinners):
- Use `<Skeleton>` component from shadcn/ui
- Animate pulse effect
- Match shape of content (e.g., table row skeletons have cell-width rectangles)

**Spinners** (for actions):
- `<Loader2>` icon with `animate-spin` class
- Used in buttons during submission
- Used in page center during initial data fetch

---

### 7. Toast Notifications

**Library**: `sonner` (React Toast component)

**Variants**:
- **Success**: Green checkmark, "Evaluation started successfully"
- **Error**: Red X, "Failed to start evaluation: Quota exceeded"
- **Info**: Blue info icon, "Dashboard refresh scheduled"
- **Warning**: Yellow alert triangle, "Silent drift detected"

**Position**: Bottom-right corner

**Duration**: 5s (auto-dismiss), or persistent for errors (manual dismiss)

---

## User Workflows

### Workflow 1: First-Time User Onboarding

1. User navigates to RedLine dashboard URL
2. Sees login page
3. Clicks "Create one →" link
4. Fills registration form (name, email, password)
5. Submits → auto-login → redirect to `/welcome`
6. Reads onboarding guide
7. Clicks "Go to Dashboard"
8. Sees empty dashboard with "Register your first agent" CTA
9. Opens terminal, runs:
   ```bash
   pip install agentbench
   agentbench login --base-url https://redline.example.com --api-key [from settings]
   agentbench init --agent my-agent
   agentbench push-suite eval-suites/my-agent/baseline.yaml
   agentbench register-version --agent my-agent --version-label v1
   agentbench run --agent my-agent --suite baseline
   ```
10. Refreshes dashboard → sees first agent, first run

---

### Workflow 2: Running an Evaluation (Web)

1. User navigates to `/agent`
2. Clicks on agent row
3. On agent detail page, clicks "Run Evaluation" button
4. Modal opens:
   - Version dropdown (defaults to latest)
   - Suite dropdown
   - "Run" button
5. Clicks "Run" → modal closes, toast: "Evaluation started"
6. Page auto-refreshes (React Query polling) to show "Running" status
7. After 30-60s, status changes to "Completed"
8. User clicks on new run in eval history table
9. Navigates to run detail page → sees case-by-case results

---

### Workflow 3: Investigating a Failed Gate

1. User receives Slack notification: "Agent rag-agent FAILED gate check on PR #42"
2. Opens dashboard → sees red alert banner on homepage
3. Clicks alert → navigates to agent detail page
4. Sees latest run with "GATE: FAIL" badge
5. Expands gate result card → sees:
   ```
   ❌ Pass rate: 80% < 90% required
   ```
6. Clicks on run link → navigates to run detail page
7. Scans cases table → sees 3 failed cases highlighted red
8. Clicks first failed case → expands transcript
9. Sees:
   ```
   ❌ LLMJudgeScorer: Response does not satisfy rubric; it is evasive
   ```
10. Reads agent's response — identifies issue (hallucination)
11. Opens code editor, fixes prompt
12. Commits + pushes to new branch
13. GitHub Actions runs `agentbench ci-check` automatically
14. Receives Slack notification: "Agent rag-agent PASSED gate check ✅"
15. Merges PR

---

### Workflow 4: Detecting Silent Drift

1. Provider (Gemini) updates model `gemini-2.5-flash` with silent release
2. Scheduled cron job runs eval on latest agent version
3. Drift detection algorithm compares last 5 runs' pass rates
4. Detects: baseline avg 95%, current 82% (delta = -13% > threshold 10%)
5. Creates `DriftAlert` record
6. User logs into dashboard next morning
7. Sees yellow alert banner: "⚠️ Model drift detected on rag-agent"
8. Clicks alert → navigates to agent detail page, "Behavior Diffs" tab
9. Sees new diff card: "v1 → v1 (same code, different behavior)"
10. Classification: 🟡 SILENT_DRIFT
11. Clicks "View diff" → sees side-by-side responses changed
12. Realizes provider updated model under the hood
13. Options:
    - Accept new behavior → clicks "Approve Change"
    - Revert behavior → pins to older model version in code

---

### Workflow 5: Load Testing Before Production

1. Developer ready to deploy new agent version to production
2. Runs CLI command:
   ```bash
   agentbench load \
     --agent rag-agent \
     --version v2 \
     --message "How many days do I have to return an item?" \
     --concurrency 50 \
     --duration 60
   ```
3. Load test starts, runs for 60 seconds
4. CLI polls status, shows progress bar
5. Test completes, CLI prints summary:
   ```
   Load Test Complete
   
   Total requests: 965
   Error rate: 0.1%
   p50 latency: 130ms
   p95 latency: 250ms
   p99 latency: 420ms
   Cost/hour: $32.50
   
   Report: https://redline.example.com/load-run/lt_42
   ```
6. Developer opens report URL in browser
7. Sees latency distribution chart — p99 is 420ms (acceptable for <500ms SLO)
8. Sees cost/hour: $32.50 (acceptable for expected 1000 req/hr in prod = $32.50/hr)
9. Approves deployment based on load test results

---

## Design System

### Color Palette

**Primary Colors** (from Tailwind config):
- Primary: `hsl(222.2 47.4% 11.2%)` (dark blue-gray)
- Primary Foreground: `hsl(210 40% 98%)` (off-white)

**Semantic Colors**:
- Success: `hsl(142.1 76.2% 36.3%)` (green)
- Destructive: `hsl(0 84.2% 60.2%)` (red)
- Warning: `hsl(38 92% 50%)` (yellow)
- Muted: `hsl(210 40% 96.1%)` (light gray background)

**Status Colors**:
- PASS: Green (`bg-green-100`, `text-green-800`)
- FAIL: Red (`bg-red-100`, `text-red-800`)
- RUNNING: Yellow (`bg-yellow-100`, `text-yellow-800`)
- PENDING: Gray (`bg-gray-100`, `text-gray-800`)

---

### Typography

**Font Stack**: `font-sans` (system font stack via Tailwind)
- -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif

**Hierarchy**:
- **h1**: `text-4xl font-bold` (page titles)
- **h2**: `text-2xl font-semibold` (section headers)
- **h3**: `text-xl font-medium` (card headers)
- **Body**: `text-base` (default)
- **Small**: `text-sm` (secondary text, captions)
- **Tiny**: `text-xs` (labels, timestamps)

---

### Spacing

**Consistent spacing scale** (Tailwind):
- `space-y-2` (0.5rem = 8px): Tight vertical spacing (form fields)
- `space-y-4` (1rem = 16px): Default vertical spacing (cards)
- `space-y-6` (1.5rem = 24px): Section spacing
- `space-y-8` (2rem = 32px): Page section dividers

**Container padding**: `p-6` (1.5rem) on cards, `p-8` (2rem) on pages

---

### Responsive Breakpoints

- **Mobile**: <640px (single column)
- **Tablet**: 640-1024px (2-column grid where possible)
- **Desktop**: >1024px (3-column grid on dashboard)

**Mobile Navigation**: Sidebar collapses to hamburger menu on <768px

---

### Accessibility

**WCAG 2.1 AA Compliance**:
- Color contrast ratios: ≥4.5:1 for normal text, ≥3:1 for large text
- All interactive elements have focus states (`:focus-visible` ring)
- Form inputs have associated labels (not just placeholders)
- Icon-only buttons have `aria-label` attributes
- Status badges have semantic HTML (`<span role="status">`)

**Keyboard Navigation**:
- Tab order follows visual flow
- Modals trap focus
- Escape key closes modals/dropdowns
- Enter key submits forms

---

### Animation & Motion

**Principle**: Purposeful motion only (no gratuitous animation)

**Used for**:
- **Loading states**: Skeleton pulse, spinner rotation
- **Transitions**: Fade-in on page load (200ms), modal open/close (150ms)
- **Hover states**: Scale 1.02 on cards (100ms ease-out)
- **Toast notifications**: Slide-in from bottom-right (200ms)

**Respect user preferences**: `prefers-reduced-motion` media query disables all non-essential animations

---

## Technical Implementation Notes

### State Management Patterns

**Server State** (TanStack Query):
```typescript
const { data: agent, isLoading, error } = useQuery({
  queryKey: ['agent', agentId],
  queryFn: () => apiFetch<Agent>(`/agents/${agentId}`),
  staleTime: 30_000, // 30s
  refetchInterval: 60_000, // Auto-refresh every 60s
});
```

**Local State** (useState):
Used only for UI state (modal open/closed, form inputs, selected tab)

**No global state management** (no Redux/Zustand) — React Query handles all server state

---

### API Error Handling

**Pattern**:
```typescript
try {
  await apiFetch('/eval-runs', { method: 'POST', body: JSON.stringify(payload) });
  toast.success('Evaluation started');
} catch (err) {
  if (err instanceof AuthRequiredError) {
    // User logged out, redirect handled by RequireAuth
  } else if (err instanceof ForbiddenError) {
    toast.error('You do not have permission to perform this action');
  } else if (err instanceof ApiError) {
    toast.error(err.message);
  } else {
    toast.error('An unexpected error occurred');
    console.error(err);
  }
}
```

**Automatic retry**: React Query retries failed queries 3x with exponential backoff (unless 401/403)

---

### Performance Optimizations

1. **Code Splitting**: Each page lazy-loaded via `React.lazy()` + `Suspense`
2. **Memoization**: `useMemo` for expensive computations (chart data transformations)
3. **Virtualization**: Large tables (>100 rows) use `react-virtual` for DOM recycling
4. **Image Optimization**: SVG icons (Lucide) load instantly, no raster images in critical path
5. **Bundle Size**: Dashboard bundle <200KB gzipped (Vite tree-shaking + minification)

---

## Conclusion

The RedLine dashboard provides a **comprehensive, production-grade UI** for agent reliability engineering. Every page serves a specific purpose in the **eval → gate → deploy** lifecycle, with:

- **Clarity**: Status badges, color coding, and empty states guide users
- **Efficiency**: One-click actions, keyboard shortcuts, and auto-refresh reduce friction
- **Transparency**: Full drill-down from workspace overview → agent → run → case → turn
- **Safety**: RBAC, audit logs (future), and confirmation dialogs prevent accidental actions

**Next Steps**: After reading this guide, you understand what the dashboard shows. The **DEMO_GUIDE.md** will show you **how to present it**.
