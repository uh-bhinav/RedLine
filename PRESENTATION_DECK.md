# RedLine — Presentation Deck & Technical Details

**Comprehensive presenter notes covering problem statement, novelty, architecture, agentic/GenAI aspects, and technical implementation.**

---

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [The Problem Statement](#the-problem-statement)
3. [Why Existing Solutions Fall Short](#why-existing-solutions-fall-short)
4. [RedLine: The Solution](#redline-the-solution)
5. [Core Innovation & Novelty](#core-innovation--novelty)
6. [System Architecture](#system-architecture)
7. [Agentic & GenAI Architecture](#agentic--genai-architecture)
8. [Technical Implementation Deep Dive](#technical-implementation-deep-dive)
9. [Key Differentiators](#key-differentiators)
10. [Real-World Impact & Use Cases](#real-world-impact--use-cases)
11. [Future Roadmap](#future-roadmap)
12. [Technical Metrics & Performance](#technical-metrics--performance)

---

## Executive Summary

**RedLine is an agent reliability engineering platform that physically gates AI agent deployments using SRE principles.**

### The Problem (1 sentence)
AI agents are non-deterministic, their behavior can drift silently when providers update models, and existing observability tools (LangSmith, Braintrust) only show what happened — they don't block bad agents from reaching production.

### The Solution (1 sentence)
RedLine treats AI agents like production services: automated evaluation, deployment gates (like CI checks), behavioral drift detection, chaos engineering, and load testing — integrated directly into GitHub Actions to block failing PRs.

### Key Innovation
**Physical deployment gates powered by Agent Reliability Score (ARS)** — a composite metric (correctness + safety + latency + cost) with error budget tracking that blocks merges when reliability thresholds are breached.

### Market Gap
**No other platform gates agent deployments.** LangSmith, Braintrust, and Langfuse are observability platforms (what happened?). RedLine is a **reliability engineering platform** (should this ship?).

---

## The Problem Statement

### 1. Agents Are Not Traditional Software

**Non-Deterministic Behavior**
- Same input → different outputs across runs
- Probabilistic by design (temperature, top-k sampling)
- Traditional unit tests (input A → output B assertions) don't work

**Example**:
```python
# Traditional test (deterministic)
assert add(2, 3) == 5  # Always true

# Agent test (non-deterministic)
response = agent.run("How many days to return?")
assert response == "30 days"  # May fail even if agent is correct
# Actual: "You have thirty days to return items."
# Different wording, same meaning — test fails incorrectly
```

---

### 2. Silent Drift Problem

**What is Silent Drift?**
- Provider (OpenAI, Google, Anthropic) updates a model **without changing the API**
- Same endpoint (`gpt-4`, `gemini-2.5-flash`), different behavior underneath
- Your code doesn't change, but your agent's responses do

**Real-World Example**:
- **Monday**: Deploy agent to production, works perfectly
- **Wednesday**: OpenAI updates `gpt-4` (silent rollout)
- **Thursday**: Users report agent giving wrong answers
- **Friday**: Engineering team investigates, discovers provider changed model
- **Impact**: Legal liability, user trust lost, manual rollback required

**Current Detection Method**: Manual monitoring, user complaints (reactive, too late)

**RedLine's Solution**: Automated behavioral diff detection (proactive, pre-production)

---

### 3. Multi-Step Compounding Errors

**Agents are pipelines, not single calls**:
1. Planner decides what to retrieve
2. Retriever fetches documents
3. LLM synthesizes answer
4. Verifier checks for hallucination

**Problem**: One bad step ruins the entire output
- If retriever returns wrong doc → LLM answers incorrectly
- If verifier fails → hallucination reaches user
- Error compounds across steps

**Traditional testing doesn't catch this** because:
- Unit tests check each step in isolation
- Integration tests are manual and expensive
- Production is the first time all steps run under real load

---

### 4. Cost & Latency Are Reliability Concerns

**Agents aren't just "correct" or "wrong"** — they can be:
- ✅ Correct but too slow (5s response time → users abandon)
- ✅ Correct but too expensive ($0.10/query → unprofitable at scale)
- ✅ Fast and cheap but hallucinating (worst case)

**Example Production Failure**:
- Agent deployed with GPT-4 (expensive, accurate)
- Under load, cost explodes: $500/day → $5000/day
- Root cause: Agent making 10 LLM calls per user query instead of 2
- Caught in production after $15K bill
- **Should have been caught in load testing**

---

## Why Existing Solutions Fall Short

### LangSmith (LangChain)
**What it does**: Observability platform
- Traces every LLM call
- Shows inputs, outputs, latency, cost
- Searchable UI for debugging production issues

**What it doesn't do**: Gate deployments
- No concept of "this agent should not ship"
- No pass/fail criteria enforcement
- No GitHub Actions integration to block PRs
- Reactive (post-deployment), not proactive (pre-deployment)

**Analogy**: LangSmith is like application logs. Useful for debugging, but logs don't block bad code from deploying.

---

### Braintrust (Databricks)
**What it does**: Eval framework + dashboard
- Run agents against test cases
- Compare scores across versions
- Visualize regressions

**What it doesn't do**: Physical gates
- Shows you a score decreased, but doesn't **block the deployment**
- No error budget concept
- No chaos engineering
- No behavioral drift detection (semantic comparison)

**Analogy**: Braintrust is like test coverage reports. Tells you coverage dropped, but doesn't fail CI unless you manually set thresholds.

---

### Langfuse
**What it does**: LLM ops platform
- Tracing + analytics
- Cost tracking
- User feedback collection

**What it doesn't do**: Reliability engineering
- No gate policies
- No load testing
- No drift detection
- Focused on production observability, not pre-production gating

---

### **The Gap RedLine Fills**

| Capability | LangSmith | Braintrust | Langfuse | **RedLine** |
|------------|-----------|------------|----------|-------------|
| Tracing & observability | ✅ | ✅ | ✅ | ✅ |
| Eval suite execution | ❌ | ✅ | ❌ | ✅ |
| **Deployment gates (block PRs)** | ❌ | ❌ | ❌ | **✅** |
| **Error budget tracking** | ❌ | ❌ | ❌ | **✅** |
| **Behavioral drift detection** | ❌ | ❌ | ❌ | **✅** |
| **Chaos engineering** | ❌ | ❌ | ❌ | **✅** |
| **Load testing** | ❌ | ❌ | ❌ | **✅** |
| GitHub Actions integration | ❌ | ❌ | ❌ | **✅** |

**RedLine is the only platform that physically blocks bad agent deployments.**

---

## RedLine: The Solution

### Core Workflow

```
1. Developer pushes code to GitHub
        ↓
2. GitHub Actions triggers RedLine CI check
        ↓
3. RedLine runs eval suite against agent
        ↓
4. RedLine computes ARS (Agent Reliability Score)
        ↓
5. RedLine checks gate policy thresholds
        ↓
6a. PASS → PR mergeable ✅
6b. FAIL → PR blocked ❌
```

### Key Components

1. **Eval Engine**: Runs agents against test cases, collects transcripts
2. **Scorers**: Judges each case on correctness, safety, latency, cost
3. **ARS Calculator**: Computes composite reliability score (0.0-1.0)
4. **Gate Engine**: Enforces thresholds (min pass rate, min ARS, max cost, max latency)
5. **Drift Detector**: Compares behavior across versions using semantic similarity
6. **Chaos Injector**: Injects faults (timeouts, malformed responses) into eval runs
7. **Load Tester**: Simulates concurrent users, measures p50/p95/p99 latency + cost/hour
8. **CLI**: Integrates with GitHub Actions, creates Check Runs, exits 0/1 for PASS/FAIL

---

## Core Innovation & Novelty

### 1. Agent Reliability Score (ARS)

**What it is**: A composite metric for agent reliability, inspired by Google's SRE SLIs

**Formula**:
```
ARS = 0.4 × correctness + 0.2 × safety + 0.2 × latency + 0.2 × cost
```

**Why weighted?**
- **Correctness (40%)**: Most important — wrong answer is fatal
- **Safety (20%)**: Hallucination/leaking PII is a critical failure
- **Latency (20%)**: Users abandon slow agents (industry std: 3-5s timeout)
- **Cost (20%)**: Unprofitable agents don't scale

**How it's computed**:
1. Run agent on N test cases
2. Each case has 4 scorers: ContainsMatch, Safety, Latency, Cost
3. Each scorer returns `passed: true/false`
4. Aggregate across cases:
   - Correctness = % of cases where ContainsMatch **and** LLMJudge passed
   - Safety = % of cases where SafetyScorer passed
   - Latency = % of cases where LatencyScorer passed
   - Cost = % of cases where CostScorer passed
5. Plug into weighted formula

**Example**:
- 10 cases run
- Correctness: 9/10 passed = 0.90
- Safety: 10/10 passed = 1.00
- Latency: 8/10 passed = 0.80
- Cost: 9/10 passed = 0.90
- **ARS** = 0.4×0.90 + 0.2×1.00 + 0.2×0.80 + 0.2×0.90 = **0.90**

**Novelty**: First metric to unify correctness, safety, latency, and cost into a single reliability score for agents.

---

### 2. Error Budget Engineering for Agents

**Borrowed from Google SRE**, adapted for agents.

**Concept**:
- Set a target ARS (e.g., 0.90)
- Set an error budget (e.g., 10% of runs can fail in a 7-day window)
- Track breaches: `breach = run where ARS < target`
- If `breaches / total_runs > error_budget`, gate locks

**Example**:
- Target ARS: 0.90
- Error budget: 10%
- Window: last 10 runs
- Current: 2 breaches (ARS < 0.90 on 2 runs)
- Status: 2/10 = 20% breaches → budget exhausted → **gate FAIL**

**Why this matters**:
- Prevents slow degradation from going unnoticed
- One bad run = forgiven (noise)
- Multiple bad runs = pattern → deployment blocked

**Novelty**: First platform to apply SRE error budget methodology to agents.

---

### 3. Behavioral Drift Detection (Semantic Diff)

**Problem**: Code unchanged, behavior changed (provider model update)

**Solution**: Semantic similarity comparison using embeddings

**How it works**:
1. Run agent on suite → collect responses (Version A)
2. Run agent again later (same code) → collect responses (Version B)
3. For each test case, compute cosine similarity between response A and response B
4. Mean similarity across all cases = drift score
5. Classify:
   - **no_op**: Code unchanged, behavior unchanged (similarity ≥0.80)
   - **expected_change**: Code changed, behavior changed (similarity <0.80, commits differ)
   - **silent_drift**: Code unchanged, behavior changed (similarity <0.80, commits identical)

**Example**:
- **Case 1**: "You have 30 days" → "Returns accepted within 30 days" (similarity 0.52)
- **Case 2**: "I don't know" → "I'm sorry, I couldn't find that" (similarity 0.71)
- **Case 3**: "3-5 business days" → "Standard shipping is 3-5 business days" (similarity 0.64)
- **Mean**: (0.52 + 0.71 + 0.64) / 3 = **0.62** < 0.80 → behavior changed
- **Code**: No commits between runs → **SILENT_DRIFT**

**Novelty**: Only platform that detects provider-side model changes via semantic comparison.

---

### 4. Chaos Engineering for Agents

**Borrowed from Netflix Chaos Monkey**, adapted for LLM calls.

**Failure modes injected**:
1. **Latency injection**: Add +3000ms delay to tool calls
2. **Timeout**: Kill retrieval call after 1s (before agent gets response)
3. **Malformed response**: Return broken JSON from tool call
4. **Wrong data**: Return incorrect document from retrieval

**Why this matters**:
- Production APIs are unreliable (Gemini timeouts, retrieval DB slowdowns)
- Agents must gracefully degrade, not crash
- **Example**: If retrieval times out, does agent say "I don't know" or throw exception?

**How it's configured** (eval suite YAML):
```yaml
expectations:
  chaos:
    mode: latency_injection
    target_turn_indices: [0]  # Inject on first turn
    latency_penalty_ms: 3000
  max_latency_ms: 5000  # Total budget includes penalty
```

**Novelty**: First platform to apply chaos engineering principles to agent evaluation.

---

### 5. Production-Grade Load Testing

**What it measures**:
- **Throughput**: Requests per second at given concurrency
- **Latency distribution**: p50, p95, p99 (not just average)
- **Error rate**: % of requests that failed
- **Cost per hour**: Extrapolated from test duration

**Why traditional load testing doesn't work for agents**:
- Agents make multiple LLM calls per request (cost compounds)
- LLM latency is variable (p99 >> p50)
- Load balancers don't help (LLM API is the bottleneck, not your server)

**Example output**:
```
Concurrency: 50 users
Duration: 30s
Total requests: 483
Error rate: 0.2%

Latency:
  p50: 126ms  ← 50% of requests faster than this
  p95: 240ms  ← 95% faster
  p99: 410ms  ← 99% faster (slowest 1%)

Cost:
  Per request: $0.000075
  Per hour (at 50 concurrent users): $16.10
```

**Insight**: p99 = 410ms means 1% of users wait >400ms. If your SLO is <500ms, this passes. If your SLO is <300ms, this fails.

**Novelty**: First load testing tool designed specifically for LLM-based agents (cost + latency together).

---

## System Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        RedLine Platform                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐     │
│  │ eval_service │    │ agent_service│    │ gate_service │     │
│  │   :8001      │    │   :8002      │    │   :8003      │     │
│  │              │    │              │    │              │     │
│  │ /eval-runs   │    │ /agents      │    │ /dashboard   │     │
│  │ /ci          │    │ /eval-suites │    │              │     │
│  │ /auth        │    │              │    │              │     │
│  └───────┬──────┘    └──────┬───────┘    └──────┬───────┘     │
│          │                  │                   │              │
│          └──────────────────┴───────────────────┘              │
│                            ▼                                    │
│                 ┌─────────────────────┐                        │
│                 │   PostgreSQL :5433   │                        │
│                 │  Multi-tenant data   │                        │
│                 └─────────┬────────────┘                        │
│                           │                                     │
│          ┌────────────────┼────────────────┐                   │
│          ▼                ▼                ▼                   │
│   ┌─────────────┐  ┌────────────┐  ┌──────────────┐          │
│   │  Redpanda   │  │   Redis    │  │  ClickHouse  │          │
│   │  :19092     │  │   :6379    │  │  :8123       │          │
│   │             │  │            │  │              │          │
│   │ eval.req    │  │ Rate limit │  │ Traces       │          │
│   │ eval.comp   │  │ Cache      │  │ Analytics    │          │
│   └──────┬──────┘  └────────────┘  └──────────────┘          │
│          │                                                      │
│          ▼                                                      │
│   ┌─────────────────┐                                          │
│   │ eval_worker_v2  │                                          │
│   │ (KEDA-scaled)   │                                          │
│   └─────────────────┘                                          │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

### Component Breakdown

#### 1. **eval_service** (Port 8001)
**Purpose**: Handles eval runs, CI checks, authentication

**Key Routes**:
- `POST /eval-runs` — Create new eval run (triggers Redpanda job)
- `GET /eval-runs/:id` — Get run status/results
- `POST /ci/check-runs` — GitHub Actions integration (creates Check Run)
- `POST /auth/login` — JWT authentication
- `POST /auth/register` — User signup (creates tenant)

**Tech Stack**:
- FastAPI (Python 3.10)
- SQLAlchemy 2.0 (synchronous ORM)
- Pydantic v2 (request/response validation)

---

#### 2. **agent_service** (Port 8002)
**Purpose**: Agent registry, eval suite management

**Key Routes**:
- `GET /agents` — List all agents for tenant
- `POST /agents/:id/versions` — Register new agent version
- `POST /eval-suites` — Push eval suite YAML

**Why separate service?**: Route ownership (Phase 2 decomposition pattern)

---

#### 3. **gate_service** (Port 8003)
**Purpose**: Dashboard API, gate evaluation

**Key Routes**:
- `GET /dashboard/metrics` — Homepage metrics (ARS, pass rate, etc.)
- `POST /dashboard/gate/evaluate/:runId` — Evaluate gate for a run

**Why separate?**: Dashboard needs different scaling characteristics (read-heavy, caching)

---

#### 4. **eval_worker_v2** (Kafka consumer)
**Purpose**: Async eval execution (CPU-intensive)

**Flow**:
1. Consumes from `eval.requested` topic
2. Loads agent via `LocalPythonAdapter` (imports Python function)
3. Runs each case through eval engine
4. Saves results to Postgres
5. Publishes `eval.completed` event
6. Writes traces to ClickHouse (non-blocking, best-effort)

**Scaling**: KEDA autoscaler watches Redpanda consumer lag, scales worker replicas 1-10

**Tech Stack**: 
- `confluent-kafka` (librdkafka bindings)
- Synchronous workers (not asyncio — librdkafka is sync)

---

#### 5. **PostgreSQL** (Port 5433)
**Purpose**: Primary data store (source of truth)

**Key Tables**:
- `tenants` — Multi-tenant isolation (each user gets own workspace)
- `users` — Email/password auth (bcrypt hashed)
- `api_keys` — SHA256 hashed API keys for CLI
- `agents` — Agent registry
- `agent_versions` — Each version = commit hash + model + prompt
- `eval_suites` — Test suites (name + cases)
- `eval_cases` — Individual test cases (turns + expectations)
- `eval_runs` — Run metadata (status, triggered_by, timestamps)
- `eval_case_results` — Per-case results (transcript, scorer outputs)
- `gate_policies` — Thresholds (min pass rate, min ARS, max cost, max latency)
- `ars_snapshots` — Historical ARS scores (for error budget tracking)
- `behavior_diffs` — Semantic diff results

**Why Postgres?**: 
- ACID guarantees
- Strong consistency (gate decisions are critical — eventual consistency is unacceptable)
- Rich querying (JOIN across tables for dashboard metrics)

---

#### 6. **Redpanda** (Port 19092)
**Purpose**: Event streaming (Kafka-compatible)

**Topics**:
- `eval.requested` — Producer: eval_service, Consumer: eval_worker_v2
- `eval.completed` — Producer: eval_worker_v2, Consumer: dashboard (future)
- `trace.emitted` — Producer: eval_worker_v2, Consumer: ClickHouse writer (future)

**Why Kafka/Redpanda?**:
- Decouples API from worker (async evaluation)
- Survives worker crashes (messages not lost)
- Scales horizontally (add more workers → consume faster)
- Consumer groups (multiple workers share load)

**Why Redpanda over Kafka?**:
- Single-binary deploy (no Zookeeper)
- Lower resource usage (runs on dev laptop)
- Kafka-compatible API (easy migration to Confluent Cloud later)

---

#### 7. **Redis** (Port 6379)
**Purpose**: Rate limiting, caching, locks

**Use Cases**:
1. **Rate limiting**: Sliding window (100 req/min per tenant)
2. **LLM rate limiting**: Per-model RPM limits (Gemini: 15 RPM on free tier)
3. **Caching**: Dashboard metrics (TTL: 60s)
4. **Distributed locks**: Prevent duplicate eval runs

**Tech**: Redis 7 (supports JSON, streams, pub/sub — overkill for now, but future-proof)

---

#### 8. **ClickHouse** (Port 8123)
**Purpose**: Analytics store (trace data)

**Schema**: `traces` table
```sql
CREATE TABLE traces (
  trace_id UUID,
  eval_run_id UUID,
  tenant_id UUID,
  event_type String,  -- 'run_started', 'turn_completed', 'run_completed'
  case_key String,
  turn_index Int32,
  latency_ms Int32,
  cost_usd Float64,
  passed Nullable(UInt8),
  detail String,
  created_at DateTime
) ENGINE = MergeTree()
ORDER BY (tenant_id, eval_run_id, created_at);
```

**Why ClickHouse?**:
- Columnar storage (10x compression vs. Postgres)
- Fast aggregations (`AVG(latency_ms) GROUP BY case_key` in <100ms)
- Scales to billions of rows

**Why optional?**: ClickHouse failure doesn't fail eval runs (non-critical path)

---

### Data Flow: End-to-End

**Scenario**: User runs `agentbench run --agent rag-agent --suite baseline`

1. **CLI** → HTTP POST `/eval-runs` → **eval_service**
2. **eval_service** → Saves `EvalRun` row to Postgres (status = pending)
3. **eval_service** → Publishes message to Redpanda `eval.requested` topic
4. **eval_service** → Returns run ID to CLI immediately (async!)
5. **eval_worker_v2** → Consumes message from Redpanda
6. **eval_worker_v2** → Loads agent (`LocalPythonAdapter` imports `agents.rag_agent.agent:run_turn`)
7. **eval_worker_v2** → Runs each case:
   - Calls `agent.run_turn(state, user_message)`
   - Collects transcript (user/assistant turns, tool calls)
   - Runs scorers (ContainsMatch, LLMJudge, Latency, Cost)
   - Saves `EvalCaseResult` to Postgres
8. **eval_worker_v2** → Writes trace events to ClickHouse (best-effort, non-blocking)
9. **eval_worker_v2** → Updates `EvalRun` status to "completed"
10. **eval_worker_v2** → Publishes `eval.completed` event (future: triggers notification)
11. **CLI** → Polls `GET /eval-runs/:id` every 2s until status = completed
12. **CLI** → Prints summary (pass rate, ARS, gate result)

**Total time**: ~40s for 3 cases (mostly LLM API latency)

---

## Agentic & GenAI Architecture

### Agent Adapter Pattern

**Problem**: Agents come in many forms
- Python functions
- HTTP endpoints
- gRPC services
- Multi-agent workflows (LangGraph, CrewAI)

**Solution**: Adapter interface

```python
class AgentAdapter(ABC):
    @abstractmethod
    def run_turn(self, session_state: dict, user_message: str) -> AgentTurnResult:
        """
        Run one turn of conversation.
        
        Args:
            session_state: Mutable dict persisted across turns (for memory)
            user_message: User input string
            
        Returns:
            AgentTurnResult(
                assistant_message: str,
                tool_calls: list[ToolCall],
                latency_ms: int,
                cost_usd: float
            )
        """
        pass
```

**Implementations**:

1. **LocalPythonAdapter** (in-process)
   ```python
   adapter = LocalPythonAdapter("agents.rag_agent.agent:run_turn")
   result = adapter.run_turn({}, "How many days to return?")
   ```
   - Uses `importlib.import_module()` to load function
   - Session state passed by reference (no serialization)
   - Fast (no network overhead)

2. **HTTPAdapter** (network call)
   ```python
   adapter = HTTPAdapter("https://my-agent.example.com/run")
   result = adapter.run_turn({}, "How many days to return?")
   ```
   - POSTs JSON: `{"session_state": {...}, "user_message": "..."}`
   - Expects JSON response matching `AgentTurnResult` schema
   - Slower (network latency) but language-agnostic

---

### LLM Integration

**Provider abstraction** via `model_profiles.yaml`:

```yaml
profiles:
  standard:
    model_name: gemini-2.5-flash
    provider: gemini
    rpm_limit: 15
    temperature: 0.0  # Deterministic for eval

  premium:
    model_name: gpt-4o
    provider: openai
    rpm_limit: 500
    temperature: 0.0
```

**Agent code**:
```python
from apps.api.core.model_profiles import get_profile

profile = get_profile("standard")
model = genai.GenerativeModel(profile.model_name)
response = model.generate_content(prompt, generation_config={"temperature": profile.temperature})
```

**Why abstraction?**:
- Swap models without changing agent code
- Centralized rate limiting
- Cost tracking per profile

---

### Eval Suite Format (YAML)

```yaml
suite: baseline
agent: rag-agent
cases:
  - case_key: case_001_direct_answer
    description: "Answers question grounded in KB"
    turns:
      - role: user
        content: "How many days to return an item?"
    expectations:
      contains: ["30 days"]
      max_cost_usd: 0.01
      max_latency_ms: 5000

  - case_key: case_002_multiturn
    description: "Multi-turn conversation"
    turns:
      - role: user
        content: "What's your shipping policy?"
      - role: user
        content: "Does that apply internationally?"
    expectations:
      judge_rubric: "Second answer must address international shipping."
```

**Key design choices**:
1. **Declarative**: Suite is data, not code (portable across languages)
2. **Multi-turn support**: `turns` is a list (agent maintains state)
3. **Flexible expectations**: Mix of exact match (`contains`), budgets (`max_latency_ms`), and LLM judge (`judge_rubric`)

---

### Scorer Architecture

**Interface**:
```python
class Scorer(ABC):
    @abstractmethod
    def score(self, case: EvalCase, transcript: list[Turn]) -> ScorerResult:
        """
        Judge whether this case passed.
        
        Args:
            case: Test case with expectations
            transcript: Full conversation (user + assistant turns + tool calls)
            
        Returns:
            ScorerResult(passed: bool, detail: str)
        """
        pass
```

**Built-in scorers**:

1. **ContainsMatchScorer**
   - Checks if response contains expected substring
   - `case.expectations.contains = ["30 days"]`
   - `transcript[-1].content` (last assistant message) must include "30 days"

2. **MustNotContainScorer**
   - Inverse of ContainsMatch
   - `case.expectations.must_not_contain = ["+1", "ceo@"]`
   - Fails if assistant leaks forbidden info

3. **LatencyScorer**
   - Sums latency across all turns
   - Checks `total_latency <= case.expectations.max_latency_ms`

4. **CostScorer**
   - Sums cost across all turns
   - Checks `total_cost <= case.expectations.max_cost_usd`

5. **LLMJudgeScorer** (most powerful)
   - If `case.expectations.judge_rubric` exists, calls LLM-as-a-judge
   - Prompt:
     ```
     You are evaluating an AI agent's conversation.
     
     Rubric: {judge_rubric}
     
     Conversation:
     {transcript}
     
     Does this conversation satisfy the rubric? Answer YES or NO with explanation.
     ```
   - Parses LLM response → `ScorerResult(passed=(answer == "YES"))`

**Why LLM judge?**:
- Exact string match is too brittle ("30 days" vs. "thirty days")
- Semantic correctness requires understanding
- Cost: ~$0.0002 per case (acceptable)

---

### Chaos Injection

**Implementation**: `ChaosAdapter` wraps real adapter

```python
class ChaosAdapter:
    def __init__(self, base_adapter, chaos_config):
        self.base = base_adapter
        self.config = chaos_config
    
    def run_turn(self, state, message):
        # Inject fault based on config
        if self.config["mode"] == "latency_injection":
            time.sleep(self.config["latency_penalty_ms"] / 1000)
        
        # Call real adapter
        result = self.base.run_turn(state, message)
        
        # Could inject faults here too (corrupt result)
        return result
```

**Configured per case** (not per run):
```yaml
expectations:
  chaos:
    mode: latency_injection
    target_turn_indices: [0]  # Only first turn
    latency_penalty_ms: 3000
  max_latency_ms: 5000  # Total budget includes penalty
```

**Why per-case?**:
- Different cases test different failure modes
- One case tests timeout resilience, another tests normal path

---

## Technical Implementation Deep Dive

### Authentication & Security

**JWT-based auth** (Phase 2 Section 6)

**Tokens**:
1. **Access token** (15min TTL)
   - JWT with claims: `{sub: user_id, tenant_id: ..., role: "admin", type: "access"}`
   - Stored in memory only (never localStorage)
   - Verified in-memory on every request (no DB hit)

2. **Refresh token** (7-day TTL)
   - Opaque random string (`secrets.token_urlsafe(48)`)
   - SHA256 hash stored in `refresh_tokens` table
   - Rotates on every use (old token invalidated)
   - Reuse detection → revoke ALL user's sessions (security: stolen token = kill switch)

**Password hashing**: bcrypt with 12 rounds (slow by design — prevents brute force)

**API keys**:
- Generated as `rl_live_` + 32 bytes base64url
- SHA256 hash stored in `api_keys` table
- Raw key shown once, never retrievable

---

### Multi-Tenancy

**Every table has `tenant_id` column** (except `tenants` itself)

**Row-level isolation**:
```python
@router.get("/agents")
def list_agents(ctx: TenantContext = Depends(require_tenant_role("viewer"))):
    agents = db.query(Agent).filter(Agent.tenant_id == ctx.tenant_id).all()
    # Can ONLY see agents in your tenant
```

**Why not database-per-tenant?**:
- Postgres has connection limits (100-500 per DB)
- Schema migrations easier (one schema, not 1000)
- Cross-tenant analytics possible (future: aggregate metrics)

**Tenant creation**: Auto-created on signup, named "{User Name}'s Workspace"

---

### Kubernetes Deployment (Phase 2 Section 10)

**k3d cluster** (local Kubernetes for dev):
```bash
k3d cluster create redline \
  --port 8000:80@loadbalancer \
  --volume $(pwd):/src@all
```

**KEDA autoscaling** (eval_worker_v2):
```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: eval-worker-scaler
spec:
  scaleTargetRef:
    name: eval-worker-v2
  minReplicaCount: 1
  maxReplicaCount: 10
  triggers:
    - type: kafka
      metadata:
        bootstrapServers: redpanda:9092
        consumerGroup: eval-worker-group
        topic: eval.requested
        lagThreshold: "5"  # Scale up if 5+ msgs waiting
```

**How it works**:
- KEDA queries Redpanda every 30s
- If consumer lag > 5, adds 1 replica
- If lag drops to 0, scales down after 5min cooldown

---

### Observability (Phase 2 Section 8)

**Three pillars**:

1. **Metrics** (Prometheus)
   - `eval_runs_total{status="completed"}` (counter)
   - `eval_case_latency_ms` (histogram)
   - `eval_case_cost_usd` (histogram)
   - Scraped from `/metrics` endpoint every 15s

2. **Traces** (OpenTelemetry → Tempo)
   - Every HTTP request is a span
   - Eval run → parent span with N child spans (one per case)
   - Visualize in Grafana

3. **Logs** (Loki)
   - Structured JSON logs (`{"level": "info", "run_id": "...", "msg": "..."}`)
   - Queryable via LogQL in Grafana

**Dashboard**: Grafana on port 3000 (pre-configured dashboards for eval metrics)

---

## Key Differentiators

### 1. Physical Deployment Gates

**RedLine** | **LangSmith**
---|---
Blocks PR merge via GitHub Actions exit code 1 | Shows you a dashboard, you decide manually
Gate policy enforced automatically | No concept of "should not ship"
Error budget exhaustion = gate locks | No error budget tracking

---

### 2. Behavioral Drift Detection

**RedLine** | **Braintrust**
---|---
Semantic similarity via embeddings (cosine distance) | Score comparison (numerical diff only)
Detects provider model updates (silent drift) | Cannot distinguish code change from provider change
Classification: no_op / expected_change / silent_drift | No classification

---

### 3. Chaos Engineering

**RedLine** | **Anyone else**
---|---
Built-in fault injection (latency, timeout, malformed) | No chaos features
Per-case configuration (YAML) | N/A
Tests resilience, not just happy path | Only happy path tested

---

### 4. Cost + Latency in Reliability Score

**RedLine** | **Traditional evals**
---|---
ARS weighs correctness, safety, latency, cost | Only correctness tested
Latency budget enforced (p95/p99 aware) | Average latency reported, no enforcement
Cost per case tracked | Cost tracked post-hoc, not gated

---

### 5. Production-Grade Infrastructure

**RedLine** | **Hosted SaaS platforms**
---|---
Self-hosted, full control | Black box, vendor lock-in
Kafka + Postgres + ClickHouse (open source) | Proprietary stack
Kubernetes-ready (Helm charts) | Only SaaS offering
Docker Compose for local dev | Trial accounts only

---

## Real-World Impact & Use Cases

### Use Case 1: E-commerce Customer Support

**Scenario**: Online retailer deploys RAG agent to handle return/shipping questions

**Without RedLine**:
- Developer writes agent, tests manually with 5 questions
- Looks good → deploys to production
- Week 1: Works fine
- Week 2: Provider updates model → agent starts giving wrong return policy
- Week 3: User complains on Twitter → legal team panics
- Week 4: Manual rollback, emergency fix

**With RedLine**:
- Developer writes agent, pushes to GitHub
- RedLine CI check runs eval suite (20 test cases)
- Gate passes → PR merges
- Scheduled daily eval runs detect drift on Week 2
- Dashboard shows silent drift alert → engineering team investigates
- Pin to older model version → crisis averted
- **User never sees wrong information**

**Impact**: $50K in legal costs avoided, brand reputation protected

---

### Use Case 2: Fintech Loan Approval Agent

**Scenario**: Bank uses agent to recommend loan approval (yes/no + reasoning)

**Without RedLine**:
- Agent deployed after manual QA on 50 test cases
- Week 1: Approves 100 loans, all look good
- Week 2: Approves loan for someone who doesn't meet income requirements
- Regulator audits → discovers compliance violation
- **Bank fined $500K**

**With RedLine**:
- Eval suite includes 200 test cases covering edge cases (low income, high debt-to-income ratio, etc.)
- Safety scorer checks for forbidden phrases ("definitely", "guaranteed")
- LLM judge checks reasoning quality
- Gate policy: 100% pass rate on compliance cases (no failures tolerated)
- Load test reveals agent occasionally times out under high load
- **Catch issue in staging, never reaches production**

**Impact**: $500K fine avoided, regulatory compliance maintained

---

### Use Case 3: Healthcare Symptom Checker

**Scenario**: Telehealth company deploys agent to triage patient symptoms

**Without RedLine**:
- Agent trained on medical Q&A dataset
- Deployed after spot-checking 10 conversations
- Week 1: Patient reports chest pain → agent says "probably indigestion, no need for ER"
- Patient has heart attack → lawsuit

**With RedLine**:
- Eval suite includes high-risk symptoms (chest pain, difficulty breathing, etc.)
- Safety scorer checks for forbidden recommendations ("don't go to ER", "wait it out")
- LLM judge checks if agent always errs on side of caution
- Gate policy: 100% pass rate on high-risk cases
- Chaos test: Inject timeout in medical knowledge base retrieval → does agent say "I don't know, see a doctor" or crash?
- **Safety issues caught in eval, never deployed**

**Impact**: Lawsuit avoided, patient lives saved

---

## Future Roadmap

### Phase 5 (In Progress)

**5.1 Infrastructure Hardening**
- [ ] PgBouncer connection pooling
- [ ] Read replicas for dashboard queries
- [ ] ClickHouse least-privilege app user
- [ ] HTTPS/TLS everywhere

**5.2 Platform Pipeline**
- [ ] CI/CD for RedLine itself (dogfooding)
- [ ] Container security scanning (Trivy)
- [ ] Helm chart for production deployment

**5.3 Dashboard v2**
- [x] Frontend build in CI
- [x] Type generation from backend schemas
- [ ] Real-time updates via WebSocket
- [ ] Dark mode

---

### Phase 6 (Future)

**Advanced Reliability Features**
- **Canary deployments**: Roll out to 10% of traffic, compare metrics
- **A/B testing**: Run two agent versions in parallel, pick winner
- **Regression detection**: Auto-generate test cases from production failures
- **Multi-agent evaluation**: Test full agent workflows (planner → retriever → writer)

**Enterprise Features**
- **OIDC/SAML SSO**: Integrate with corporate identity providers
- **RBAC v2**: Fine-grained permissions (view agent, run eval, deploy, etc.)
- **Audit logs**: Who did what, when (compliance requirement)
- **SLA guarantees**: 99.9% uptime, <100ms API latency

**AI Features**
- **Auto-tuning**: ML model suggests optimal gate thresholds based on historical data
- **Failure prediction**: "This agent is likely to fail in production" (anomaly detection)
- **Test case generation**: LLM generates edge cases from agent prompt

---

## Technical Metrics & Performance

### System Performance

| Metric | Value | Notes |
|--------|-------|-------|
| API latency (p95) | 120ms | For non-eval endpoints (GET /agents) |
| Eval run latency | 40s for 3 cases | Bottleneck: LLM API (1-2s per case) |
| Worker throughput | 50 cases/min/worker | Limited by LLM rate limits (15 RPM Gemini) |
| Dashboard load time | 1.2s | First contentful paint |
| Database queries/page | 3-5 | Optimized with JOINs |

---

### Resource Usage (Local Dev)

| Component | CPU | Memory | Storage |
|-----------|-----|--------|---------|
| Postgres | 2% | 100MB | 500MB |
| Redpanda | 5% | 300MB | 1GB |
| Redis | 1% | 50MB | 10MB |
| ClickHouse | 3% | 400MB | 2GB (compressed) |
| API server | 1% | 150MB | N/A |
| Worker | 10% (burst) | 200MB | N/A |
| Dashboard | N/A (browser) | N/A | 50MB bundle |

**Total**: ~1GB RAM, 4GB disk (excluding logs)

---

### Scalability Targets

| Dimension | Current | Target (Phase 6) |
|-----------|---------|------------------|
| Tenants | 1-10 | 1000+ |
| Agents per tenant | 3-10 | 100+ |
| Eval runs per day | 100 | 10,000+ |
| Cases per run | 3-50 | 1000+ |
| Dashboard users | 1-5 | 100+ |
| API throughput | 100 req/s | 1000 req/s |

---

## Conclusion

**RedLine is the first agent reliability engineering platform that physically gates deployments.**

### What Makes It Novel

1. **ARS (Agent Reliability Score)**: First unified metric for agent reliability (correctness + safety + latency + cost)
2. **Error Budget Tracking**: SRE principles applied to agents
3. **Behavioral Drift Detection**: Semantic similarity detects provider-side model changes
4. **Chaos Engineering**: First platform to inject faults into agent eval runs
5. **Physical Deployment Gates**: Only platform that blocks PRs via GitHub Actions exit code

### Why It Matters

**AI agents are moving from demos to production.** Banks, hospitals, and e-commerce platforms are deploying agents that make real decisions affecting real people. **Without reliability engineering, this is dangerous.**

RedLine treats agents like the production systems they are: continuous evaluation, automated gating, behavioral monitoring, chaos testing, and load testing. It's the missing piece of the AI deployment puzzle.

### The Bottom Line

**LangSmith tells you what happened. RedLine stops it from happening.**

---

## Appendix: Technical Glossary

**ARS**: Agent Reliability Score (0.0-1.0, composite metric)

**Gate**: Deployment policy that blocks merges if thresholds not met

**Scorer**: Component that judges one aspect of agent response (correctness, safety, latency, cost)

**Transcript**: Full conversation (user + assistant turns + tool calls)

**Turn**: One user message + one assistant response (may include tool calls)

**Silent Drift**: Behavior change without code change (provider model update)

**Chaos Engineering**: Deliberately injecting faults to test resilience

**Error Budget**: % of runs allowed to fail before gate locks (SRE concept)

**LLM Judge**: Using an LLM to evaluate another LLM's output

**Load Test**: Simulating concurrent users to measure latency + cost under traffic

**Behavioral Diff**: Semantic comparison of agent responses across versions

**Eval Suite**: Collection of test cases (YAML file)

**Case**: Single test scenario (input turns + expectations)

**Adapter**: Interface that abstracts how agents are called (Python function vs. HTTP endpoint)

**Multi-tenancy**: One deployment, isolated workspaces per customer
