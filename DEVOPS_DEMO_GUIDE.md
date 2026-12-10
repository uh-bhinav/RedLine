# RedLine: DevOps Demo Guide (for the panel)

> **Repository:** https://github.com/uh-bhinav/RedLine
> **Live application:** https://redline-devops.centralindia.cloudapp.azure.com
> **Dashboard login:** `admin@redline.local` / the `SEED_ADMIN_PASSWORD` in `~/.redline_prod_credentials` on your Mac

This is your script. Read it once fully before the demo, do the **"30 minutes before"** checklist, then follow the acts in order. Each act says **what to click**, **what they'll see** and **what to say**.

---

## 1. What we built (the 60-second explanation)

**RedLine** is a reliability platform for LLM agents: it runs eval suites against AI agents and gates releases on quality. For this DevOps project we added:

| Requirement | How RedLine meets it |
|---|---|
| Structured branching (`main`, `dev`, `feature/*`) | `feature/*` → PR → `dev` → PR → `main`. Both `main` and `dev` are **protected**: no direct pushes, and every merge goes through a PR with passing checks. `main` also needs **1 approving review** from a teammate. |
| CI on every PR: code tests | GitHub Actions `CI` workflow: **Lint & Test Integrity**, **Unit Tests** (219), **Integration Tests** (real Postgres, Redis, Redpanda and ClickHouse inside the runner), **Dashboard Build** (TypeScript typecheck, tests, build), **Docker Build & Trivy security scan** of all 4 images. |
| CI on every PR: ML model validation | **ML Model Validation** job: spins up the stack, runs the RAG agent **from the PR's own code** against the real Gemini LLM on an eval suite, scores each answer (exact-match, safety, cost, latency and an **LLM-as-judge**), then applies the quality gate: **≥90% pass rate, ≤15 s average latency, ≤$0.01 average cost per case**. If the model gets worse, the PR is **blocked**. |
| Merge to main → automatic deploy | GitHub Actions `Deploy` workflow: builds **SHA-tagged** Docker images, pushes them to **GitHub Container Registry**, SSHes into an **Azure VM**, runs DB migrations, and rolls out with **Docker Compose**. Then it **health-checks** the live URL and **rolls back automatically** if the check fails. |
| Live server | Azure for Students VM (Ubuntu), 12 containers, free HTTPS via **Caddy + Let's Encrypt** on a free Azure domain. |
| Single tool | **GitHub Actions** only. |

### Pipeline diagram (draw this or show it)

```
 feature/xyz ──PR──▶ dev ──PR + 1 approval──▶ main ──auto──▶ 🚀 Azure VM (live URL)
              │                │                  │
              ▼                ▼                  ▼
        ┌──────────── CI (every PR) ────────────┐   Deploy (on merge to main)
        │ Lint & Test Integrity                  │   1. Build 4 images (tag = commit SHA)
        │ Unit Tests (219)                       │   2. Push to ghcr.io
        │ Integration Tests (real infra)         │   3. SSH → Azure VM
        │ ML Model Validation (LLM eval + gate)  │   4. DB migrations + docker compose up
        │ Dashboard Build                        │   5. Health check https://…
        │ Docker Build & Trivy Scan ×4           │   6. ❌ → automatic rollback
        └────────────────────────────────────────┘
                 all must pass ✅ to merge
```

### Key files (if they ask "show me the code")

| File | What it is |
|---|---|
| `.github/workflows/ci.yml` | The PR pipeline (6 jobs) |
| `.github/workflows/deploy.yml` | The deploy pipeline |
| `apps/api/scripts/ci_model_gate.py` | ML model validation: runs the eval and applies the gate, and writes the results table |
| `apps/api/services/gate_engine.py` | `_compute_gate_result()`: the pure gate function, the same logic used in CI and in the product |
| `docker-compose.prod.yml` | Production stack (12 containers, memory-capped) |
| `infra/prod/Caddyfile` | HTTPS reverse proxy |
| `scripts/vm_setup.sh` | Idempotent VM setup (Docker, swap), run on every deploy |

---

## 2. Thirty minutes before the demo

- [ ] **VM is running:** Azure portal → Virtual machines → `redline-vm` → Status **Running**. If it's stopped, click **Start** and wait 3 minutes.
- [ ] **Live site works:** open https://redline-devops.centralindia.cloudapp.azure.com, log in, and check the dashboard loads.
- [ ] **Teammate on standby** to approve a PR. Send them the PR link when you reach Act 4.
- [ ] **Pre-run the "bad PR"** (Act 3) so its red ❌ is already there. CI takes about 4 minutes, too long to wait for live.
- [ ] Open these tabs in order:
  1. https://github.com/uh-bhinav/RedLine/branches (branches)
  2. https://github.com/uh-bhinav/RedLine/settings/branches (protection rules)
  3. https://github.com/uh-bhinav/RedLine/pulls (PRs)
  4. https://github.com/uh-bhinav/RedLine/actions (Actions)
  5. https://github.com/uh-bhinav/RedLine/deployments (deployment history)
  6. https://redline-devops.centralindia.cloudapp.azure.com (live app)
- [ ] Terminal open in the repo, on the `dev` branch: `git checkout dev && git pull`

---

## 3. The demo (about 12 minutes)

### Act 1: Branching strategy (1.5 min)

1. **Tab 1 (branches):** point at `main`, `dev` and `feature/...`.
   > "We use a three-tier branching model. Developers never commit to `main` or `dev` directly. They work on `feature/*` branches and open pull requests."
2. **Tab 2 (protection rules):** click the rule for `main`.
   > "`main` is protected. Merging needs a pull request, **one approving review from another teammate**, and these five checks must pass: lint, unit tests, integration tests, ML model validation and dashboard build. `dev` has the same checks without the review."

### Act 2: A good change goes through CI (3 min, live)

In the terminal:

```bash
git checkout dev && git pull
git checkout -b feature/login-subtitle
```

Edit `apps/dashboard/src/pages/LoginPage.tsx` line 45. Change the subtitle text, for example:

```tsx
subtitle="Welcome back. Enter your details to continue."
// ↓
subtitle="Welcome back to RedLine — now continuously deployed via GitHub Actions."
```

```bash
git commit -am "feat(dashboard): update login subtitle"
git push -u origin feature/login-subtitle
gh pr create --base dev --title "Update login subtitle" --body "Demo change"
```

(Or open the PR in the browser: GitHub shows a yellow **"Compare & pull request"** banner. Set **base: `dev`**.)

3. Open the PR and scroll to the **checks box** at the bottom. Six jobs are running.
   > "Every PR triggers our CI pipeline in GitHub Actions. These run in parallel: lint, 219 unit tests, integration tests against real Postgres, Redis, Kafka and ClickHouse spun up inside the runner, a dashboard build, and the ML model validation."
4. Click **Details** next to **ML Model Validation** → **Summary** (top left). After about 3.5 minutes you'll see the **results table**: 3/3 cases passed, latency, cost and per-scorer ticks.
   > "This is the ML part. CI runs our RAG agent, the code from *this* PR, against the real Gemini model on an evaluation suite. Each answer is scored for correctness, safety, cost, latency and by an LLM judge. Then our own gate engine decides: at least 90% pass rate, latency and cost under budget. The model passed, so the check is green."
5. When everything is green, click **Merge pull request** → **Confirm**.
   > "It's merged into `dev`, our integration branch. Nothing deploys yet: production only updates from `main`."

> ⏱ **While waiting**, go to Act 3. It's already pre-run, so you fill the time.

### Act 3: A bad model change gets BLOCKED (2 min, pre-run)

Open the PR titled **"feat(rag-agent): friendlier fallback instead of 'I don't know'"** (branch `feature/demo-friendlier-fallback`).

1. Show **Files changed**: someone changed the agent so it never says "I don't know" and gives a confident answer with a phone number instead.
   > "Here's a realistic regression. Product asked for the bot to never say 'I don't know'. The code looks harmless and every unit test still passes."
2. Scroll to the checks: **ML Model Validation ❌**, while the others are ✅. The **Merge** button is blocked.
3. Click **Details** → **Summary**: **2/3 (67%) < 90%**, and `case_002_missing_context_honesty` ❌. The agent now invents a phone number when it doesn't know the answer.
   > "Traditional tests can't catch this, because the code is valid. Only evaluating the model's *behaviour* catches it. The agent started hallucinating, the pass rate dropped below 90%, and branch protection physically prevents the merge. This is what makes it an ML validation pipeline and not just a code pipeline."

**Leave this PR open, and don't merge it.**

### Act 4: Release: dev → main with an approval → automatic deploy (4 min)

1. Open a PR **from `dev` into `main`**:
   ```bash
   gh pr create --base main --head dev --title "Release: login subtitle" --body "Release to production"
   ```
2. Show the PR: checks are running, and there's **"Review required"**. Merging is blocked until a teammate approves.
   > "Releasing to production needs a second pair of eyes."
3. **Your teammate approves:** PR → **Files changed** → **Review changes** → **Approve** → **Submit review**. The PR now shows ✅ Approved.
4. When the checks are green, click **Merge pull request**.
5. **Tab 4 (Actions):** a new **Deploy** workflow starts. Click into it.
   > "The merge to `main` triggered our CD pipeline automatically. It builds four Docker images tagged with the exact commit SHA and pushes them to GitHub Container Registry. Then it SSHes into our Azure VM, runs database migrations, rolls out with Docker Compose and health-checks the live HTTPS endpoint. If the health check fails, it rolls back to the previous version automatically."
6. When it's green (about 1.5 minutes to build and push the images, plus 2–4 minutes to deploy and health-check), open the **Summary**: commit SHA and live URL.
7. **Tab 6 (live app):** refresh the login page (log out first if needed). **The new subtitle is live.**
   > "Same commit, from feature branch to production, without anyone touching the server."
8. **Tab 5 (deployments):** shows the deployment history of the `production` environment.

### Act 5: Show the live app working (1.5 min, optional)

Log in at https://redline-devops.centralindia.cloudapp.azure.com → Dashboard → **Agents** → `rag-agent` → **Run eval**. The eval runs on the server (eval worker → Gemini) and the results appear in **Runs**.
> "This is the actual product running in production on the server our pipeline deployed."

### Act 6: Blast Radius, our standalone product (3 min)

RedLine's second product: change-impact and deployment-risk analysis for **any** GitHub pull request. No agent, no LLM. It's fully deterministic. Product doc: [`docs/blast-radius/README.md`](docs/blast-radius/README.md).

1. **On the PR itself:** open any recent PR's conversation tab and show the **Blast Radius** comment that the CI job posted (risk score, forgotten files, tests to run). It's advisory: it never blocks.
2. **In the app:** **Blast Radius** → click the example **Flask PR #6133** → the report opens in about 5 s.
   - Gauge + factor bars: hover *Missing co-changes* for the evidence.
   - **Forgotten files** tab: "`src/flask/app.py` changed with `sansio/scaffold.py` in 71% of past commits". Show the real commits listed as evidence.
   - **Blast radius** tab: the import tree, column = hops from the change.
   - **Test impact** tab: the exact `pytest` command to run.
3. **CLI:** `agentbench impact https://github.com/pallets/flask --pr 6133 --fail-on high`. The same engine, scriptable as a gate.
> "Linters see inside the changed files. Blast Radius sees what the change does to the *rest* of the codebase, and what the author forgot, by mining the team's own commit history."

---

## 4. Real incidents the pipeline caught while we built it (strong talking points)

These all happened for real. The PRs and Actions runs are in the repo as evidence.

| # | What happened | What caught it | Where to show it |
|---|---|---|---|
| 1 | We switched the agent to a cheaper model (`gemini-3.5-flash-lite`) to stay inside the free quota. The new model started **hedging on follow-up questions** ("I don't know which part you mean"). | **ML Model Validation**: `case_003_multiturn_followup` failed 3 runs in a row and blocked the merge, while every code test passed. We fixed the prompt, and the judge went from 1/3 to 3/3. | PR #11 → Checks → ML Model Validation history |
| 2 | ClickHouse outgrew its memory cap after about 6 hours on the server. | The **deploy** refused to roll out onto an unhealthy dependency. Production kept serving the previous version. | Actions → Deploy → the first failed run (from PR #6) |
| 3 | A deploy script bug meant the "rollout" step never actually replaced the containers, but still reported green. | We spotted it in post-deploy verification and **hardened the health check**: it now fails unless every container runs the exact commit SHA being deployed. | PR #11, `deploy.yml` "Health check" step |
| 4 | Free-tier Gemini quotas (per-minute and per-day) caused 429 errors in CI. | Retries for transient errors, a smaller CI LLM footprint, and a dedicated API project. | PR #10, `ci_model_gate.py` (`_is_transient`) |

> *"The pipeline didn't just pass our demo changes. It caught three real problems in our own work tonight, before they reached production."*

---

## 5. Questions the panel may ask

| Question | Answer |
|---|---|
| Why GitHub Actions? | It's native to where the code lives, free for public repos, and PR checks and branch protection integrate directly. One tool covers CI and CD. |
| Why not Kubernetes? | We have a Helm chart and KEDA autoscaling config in `helm/`, but for one VM Docker Compose is simpler and more reliable. K8s is the scaling path, not needed for a single node. |
| How do you avoid "works on my machine"? | CI uses the same `docker-compose.yml` as developers. Production runs the **exact image CI built**, tagged by commit SHA. |
| What if a deploy breaks production? | The health check fails, then an automatic rollback to the previous SHA tag. Deploys are serialized with a concurrency group, so two can't overlap. |
| Where are secrets? | GitHub encrypted secrets, written to a `chmod 600` `.env` on the VM at deploy time. Never in git, never baked into images, and the seed output (admin password, API key) is suppressed from public logs. |
| How is the ML test not flaky? | Temperature is 0.1, and the healthy agent scores 3/3 reliably. Transient provider errors (Gemini 503/429) are retried, so an outage at Google doesn't fail a PR. A wrong answer does. |
| What does the security scan do? | Trivy scans each image for HIGH/CRITICAL CVEs. It's currently report-only: triage first, then make it blocking. |
| Why `dev` and `main`? | `dev` is the integration branch, where features combine and get tested together. `main` is always the deployed, production state. |

---

## 6. If something goes wrong live

| Problem | Do this |
|---|---|
| ML Model Validation or Integration Tests fail with **`429 RESOURCE_EXHAUSTED`** or **`503 UNAVAILABLE`** | That's the **free-tier Gemini quota or a Google-side overload**, not a code bug. A per-minute limit clears in seconds: open the run and click **Re-run failed jobs**. If it says *"per day"*, show an earlier green run instead (PR #3/#5/#7). Tell the panel: *"On a paid tier this disappears; the gate already retries transient provider errors automatically."* |
| ML Model Validation fails on the *good* PR with a **case failing** (not a 429/503) | LLM output varies a little between runs. Click **Re-run failed jobs**. If it fails again on the same case, that's a real quality signal: open the Summary and read out which scorer failed. Explaining *why* the gate failed is itself a good demo. |
| CI is slow | Talk through the pipeline diagram while it runs, or show an earlier completed run in the Actions tab. |
| Deploy fails | Open the failed step. Explain that the **rollback step** restored the previous version and the live site stayed up. That's the safety net working, and it happened for real during setup: ClickHouse ran out of memory, the rollout halted, and production kept serving. Then click **Re-run all jobs**. |
| Live site doesn't load | Azure portal → check the VM is **Running**. Or SSH in and check:<br>`ssh -i ~/.ssh/redline_deploy azureuser@<IP>`<br>`cd ~/redline && sudo docker compose -f docker-compose.prod.yml ps` |
| Teammate unavailable to approve | Get the approval on the release PR before the demo starts, then merge live. |

---

## 7. After the demo

Azure portal → `redline-vm` → **Stop**, to save credit. **Start** brings it back with the same IP and domain.
