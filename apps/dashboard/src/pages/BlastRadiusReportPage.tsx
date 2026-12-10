import {
  ArrowLeft,
  ClipboardCopy,
  ExternalLink,
  EyeOff,
  Flame,
  FlaskConical,
  GitBranch,
  Loader2,
  Network,
  RefreshCw,
  Search,
  XCircle,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { BlastGraph } from "@/components/impact/BlastGraph";
import { HotspotScatter } from "@/components/impact/HotspotScatter";
import { RecommendationList, RiskBadge, RiskFactorBars, RiskGauge } from "@/components/impact/RiskVisuals";
import { CodeBlock } from "@/components/CodeBlock";
import { ErrorCard } from "@/components/ErrorCard";
import { RoleGate } from "@/components/RoleGate";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { fetchImpactMarkdown, useImpactAnalysis, useRerunImpactAnalysis } from "@/hooks/useImpact";
import { RISK_STYLE, shortSha, type ImpactAnalysisDetail, type ImpactReport } from "@/lib/impact";
import { ACTIVE_STATUSES, cn, formatDateTime, shortId } from "@/lib/utils";

const VERDICT = {
  low: "Safe to merge with a normal review.",
  medium: "Worth a careful review. Check the findings below before merging.",
  high: "Risky change. Address the findings and get an experienced reviewer.",
  critical: "Likely to break something. Fix the critical findings before merging.",
};

function Tile({ icon: Icon, label, value, note, warn }: { icon: typeof Network; label: string; value: ReactNode; note?: string; warn?: boolean }) {
  return (
    <div className="min-w-0 rounded-lg border p-3.5">
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Icon className="size-3.5" aria-hidden /> {label}
      </div>
      <div className={cn("mt-1 text-2xl font-semibold tabular-nums", warn && "text-amber-600 dark:text-amber-400")}>{value}</div>
      {note && <div className="mt-0.5 truncate text-xs text-muted-foreground">{note}</div>}
    </div>
  );
}

function Mono({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("break-all font-mono text-xs", className)}>{children}</span>;
}

const STATUS_LABEL: Record<string, string> = { A: "added", M: "modified", D: "deleted", R: "renamed", C: "copied", T: "type" };

function Header({ a }: { a: ImpactAnalysisDetail }) {
  const rerun = useRerunImpactAnalysis();
  const navigate = useNavigate();
  const copy = async () => {
    try {
      const { markdown } = await fetchImpactMarkdown(a.id);
      await navigator.clipboard.writeText(markdown);
      toast.success("Report copied as Markdown, ready to paste into the PR");
    } catch {
      toast.error("Could not copy the report");
    }
  };
  return (
    <div className="space-y-2">
      <Link to="/blast-radius" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> Blast Radius
      </Link>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="break-words text-xl font-semibold">{a.title ?? "Change analysis"}</h1>
          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
            <a href={a.repo_url} target="_blank" rel="noreferrer" className="font-mono text-xs hover:underline">
              {a.repo}
            </a>
            {a.pr_url && (
              <a href={a.pr_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:underline">
                PR #{a.pr_number} <ExternalLink className="size-3" />
              </a>
            )}
            <span className="inline-flex items-center gap-1">
              <GitBranch className="size-3.5" />
              <Mono>
                {a.base_ref ?? "base"} ({shortSha(a.base_sha)}) ← {a.head_ref ?? "head"} ({shortSha(a.head_sha)})
              </Mono>
            </span>
            {a.author && <span>by {a.author}</span>}
          </div>
        </div>
        <div className="flex gap-2">
          {a.status === "completed" && (
            <Button variant="outline" size="sm" onClick={() => void copy()}>
              <ClipboardCopy className="size-4" /> Copy for PR
            </Button>
          )}
          <RoleGate allow={["admin", "developer"]}>
            <Button
              variant="outline"
              size="sm"
              disabled={rerun.isPending || ACTIVE_STATUSES.has(a.status)}
              onClick={() => rerun.mutate(a.id, { onSuccess: (n) => navigate(`/blast-radius/${n.id}`) })}
            >
              <RefreshCw className={cn("size-4", rerun.isPending && "animate-spin")} /> Re-run
            </Button>
          </RoleGate>
        </div>
      </div>
    </div>
  );
}

function Pending({ status }: { status: string }) {
  const steps = ["Fetching the repository", "Building the dependency graph", "Mining commit history", "Scoring risk"];
  return (
    <Card>
      <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
        <Loader2 className="size-8 animate-spin text-brand" />
        <div className="font-medium">{status === "pending" ? "Queued…" : "Analysing the change…"}</div>
        <ul className="space-y-1 text-sm text-muted-foreground">
          {steps.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
        <p className="text-xs text-muted-foreground">The first analysis of a repository clones it, which can take a minute. Later runs reuse the mirror.</p>
      </CardContent>
    </Card>
  );
}

function Overview({ r }: { r: ImpactReport }) {
  const level = r.risk.level;
  return (
    <Card>
      <CardContent className="grid gap-6 p-5 lg:grid-cols-[auto_1fr]">
        <div className="flex items-center gap-4 lg:flex-col lg:items-center lg:justify-center lg:pr-2">
          <RiskGauge score={r.risk.score} level={level} />
          <div className="space-y-1.5 lg:text-center">
            <RiskBadge level={level} className="text-sm" />
            <p className={cn("max-w-[15rem] text-sm", RISK_STYLE[level].text)}>{VERDICT[level]}</p>
          </div>
        </div>
        <div className="min-w-0">
          <div className="mb-2 flex items-baseline justify-between">
            <h2 className="text-sm font-semibold">Where the score comes from</h2>
            <span className="text-xs text-muted-foreground">Hover a factor for its evidence</span>
          </div>
          <RiskFactorBars factors={r.risk.factors} />
        </div>
      </CardContent>
    </Card>
  );
}

function Tiles({ r }: { r: ImpactReport }) {
  const s = r.summary;
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
      <Tile icon={GitBranch} label="Files changed" value={s.files_changed} note={`+${s.lines_added} / −${s.lines_deleted} lines`} />
      <Tile icon={Network} label="Modules affected" value={s.production_affected ?? s.affected_files}
        note={`${s.blast_radius_pct}% of ${s.production_files ?? s.graph_files} production modules`} />
      <Tile icon={FlaskConical} label="Tests to run" value={`${s.tests_selected}/${s.tests_total}`}
        note={s.tests_total ? `${r.tests.reduction_pct}% fewer than the full suite` : "no tests found"} />
      <Tile icon={Search} label="Likely forgotten" value={s.missing_cochanges} warn={s.missing_cochanges > 0} note="historically coupled files" />
      <Tile icon={Flame} label="Hotspots touched" value={s.hotspots_touched} warn={s.hotspots_touched > 0} note="churn × complexity" />
      <Tile icon={EyeOff} label="Untested changes" value={s.untested_changes} warn={s.untested_changes > 0} note="no test reaches them" />
    </div>
  );
}

function CoChangeTab({ r }: { r: ImpactReport }) {
  const missing = r.cochange.missing;
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        Mined from {r.summary.history_commits} commits before this change. A file is listed when it changed together with a file in this
        PR in at least half of that file's commits, more often than chance (lift ≥ 1.5), and at least 3 times. <b>Hidden coupling</b> means
        there is no import between them, so no compiler, linter or test would catch the omission.
      </p>
      {missing.length === 0 ? (
        <p className="rounded-lg border p-6 text-center text-sm text-muted-foreground">Every historically coupled file was changed too.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Probably forgotten</TableHead>
                <TableHead>Usually changes with</TableHead>
                <TableHead className="text-right">Confidence</TableHead>
                <TableHead className="text-right">Times</TableHead>
                <TableHead>Evidence</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {missing.map((m) => (
                <TableRow key={m.path}>
                  <TableCell>
                    <Mono className="font-medium">{m.path}</Mono>
                    {m.hidden_coupling && (
                      <Badge variant="outline" className="ml-2 align-middle text-[10px]">hidden coupling</Badge>
                    )}
                  </TableCell>
                  <TableCell><Mono>{m.because[0].source}</Mono></TableCell>
                  <TableCell className="text-right tabular-nums">{Math.round(m.confidence * 100)}%</TableCell>
                  <TableCell className="text-right tabular-nums">{m.support}</TableCell>
                  <TableCell className="max-w-xs">
                    {m.examples.slice(0, 2).map((e) => (
                      <div key={e.sha} className="truncate text-xs text-muted-foreground">
                        <Mono className="text-foreground">{e.sha.slice(0, 7)}</Mono> {e.subject}
                      </div>
                    ))}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}

function TestsTab({ r }: { r: ImpactReport }) {
  const t = r.tests;
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
      <div className="space-y-3">
        <p className="text-sm text-muted-foreground">
          {t.selected_count} of {t.total_tests} test files can observe this change: they are changed, import it (directly or transitively),
          or historically change with it.
        </p>
        {Object.entries(t.commands).map(([name, cmd]) => (
          <CodeBlock key={name} label={`Run only the relevant tests (${name})`} code={cmd} />
        ))}
        <ul className="divide-y rounded-lg border">
          {t.selected.slice(0, 60).map((s) => (
            <li key={s.path} className="p-2.5">
              <Mono className="font-medium">{s.path}</Mono>
              <div className="text-xs text-muted-foreground">{s.reasons.join(" · ")}</div>
            </li>
          ))}
          {t.selected.length === 0 && <li className="p-6 text-center text-sm text-muted-foreground">No test can observe this change.</li>}
        </ul>
      </div>
      <Card className="h-fit">
        <CardHeader className="pb-2">
          <CardTitle className="flex items-center gap-2 text-sm">
            <EyeOff className="size-4 text-amber-600" /> Changed code no test reaches
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-1.5">
          {t.untested_changes.length === 0 ? (
            <p className="text-sm text-muted-foreground">Every changed source file is reachable from at least one test.</p>
          ) : (
            t.untested_changes.map((p) => <Mono key={p} className="block">{p}</Mono>)
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function BlastTab({ r }: { r: ImpactReport }) {
  const b = r.blast_radius;
  return (
    <div className="space-y-4">
      <BlastGraph nodes={b.graph.nodes} edges={b.graph.edges} truncated={b.graph.truncated} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Entry points affected ({b.surfaces.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1">
            <p className="mb-2 text-xs text-muted-foreground">Modules nothing else imports (apps, routers, pages, CLIs): where users meet the change.</p>
            {b.surfaces.length === 0 ? <p className="text-sm text-muted-foreground">None.</p> : b.surfaces.map((p) => <Mono key={p} className="block">{p}</Mono>)}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">All affected modules ({b.affected_total})</CardTitle>
          </CardHeader>
          <CardContent className="max-h-72 space-y-1 overflow-auto">
            {b.affected.map((m) => (
              <div key={m.path} className="flex items-baseline justify-between gap-3">
                <Mono className={cn(m.is_test && "text-muted-foreground")}>{m.path}</Mono>
                <span className="shrink-0 text-xs tabular-nums text-muted-foreground">depth {m.depth}</span>
              </div>
            ))}
            {b.affected_total === 0 && <p className="text-sm text-muted-foreground">Nothing imports the changed files.</p>}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function HotspotsTab({ r }: { r: ImpactReport }) {
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_22rem]">
      <HotspotScatter points={r.hotspots.points} />
      <Card className="h-fit">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Top hotspots in the repository</CardTitle>
        </CardHeader>
        <CardContent className="space-y-1.5">
          {r.hotspots.top.map((h) => (
            <div key={h.path} className="flex items-baseline justify-between gap-2">
              <Mono className={cn(h.changed && "font-semibold text-brand")}>{h.path}</Mono>
              <span className="shrink-0 text-xs tabular-nums text-muted-foreground">{h.score.toFixed(2)}</span>
            </div>
          ))}
          {r.hotspots.top.length === 0 && <p className="text-sm text-muted-foreground">Not enough history.</p>}
        </CardContent>
      </Card>
    </div>
  );
}

function FilesTab({ r }: { r: ImpactReport }) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>File</TableHead>
            <TableHead className="text-right">+/−</TableHead>
            <TableHead className="text-right">Complexity</TableHead>
            <TableHead className="text-right">Dependents</TableHead>
            <TableHead className="text-right">Tests</TableHead>
            <TableHead>Owners</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {r.changed_files.map((f) => (
            <TableRow key={f.path}>
              <TableCell className="max-w-md">
                <Mono className="font-medium">{f.path}</Mono>
                <div className="mt-0.5 flex flex-wrap gap-1">
                  <Badge variant="outline" className="text-[10px]">{STATUS_LABEL[f.status] ?? f.status}</Badge>
                  {f.is_test && <Badge variant="outline" className="text-[10px]">test</Badge>}
                  {f.generated && <Badge variant="outline" className="text-[10px]">generated</Badge>}
                  {f.hotspot_score >= 0.5 && <Badge variant="outline" className="text-[10px] text-amber-700 dark:text-amber-400">hotspot</Badge>}
                  {f.bus_factor === 1 && f.status !== "A" && <Badge variant="outline" className="text-[10px]">single owner</Badge>}
                </div>
              </TableCell>
              <TableCell className="whitespace-nowrap text-right font-mono text-xs">
                <span className="text-green-700 dark:text-green-400">+{f.added}</span> <span className="text-red-700 dark:text-red-400">−{f.deleted}</span>
              </TableCell>
              <TableCell className="whitespace-nowrap text-right font-mono text-xs">
                {f.complexity_after ?? f.complexity_before ?? "-"}
                {f.complexity_delta ? (
                  <span className={f.complexity_delta > 0 ? "text-amber-700 dark:text-amber-400" : "text-green-700 dark:text-green-400"}>
                    {" "}({f.complexity_delta > 0 ? "+" : ""}{f.complexity_delta})
                  </span>
                ) : null}
              </TableCell>
              <TableCell className="text-right tabular-nums">{f.language ? f.transitive_dependents : "-"}</TableCell>
              <TableCell className="text-right tabular-nums">{f.language && !f.is_test ? f.covering_tests : "-"}</TableCell>
              <TableCell className="text-xs text-muted-foreground">
                {f.new_file ? "new file" : (f.owners ?? []).slice(0, 2).map((o) => `${o.name} ${Math.round(o.share * 100)}%`).join(", ") || "-"}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function StructureTab({ r }: { r: ImpactReport }) {
  const s = r.structure;
  const Section = ({ title, empty, children, count }: { title: string; empty: string; children: ReactNode; count: number }) => (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">{title} ({count})</CardTitle>
      </CardHeader>
      <CardContent className="space-y-1">{count === 0 ? <p className="text-sm text-muted-foreground">{empty}</p> : children}</CardContent>
    </Card>
  );
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Section title="Broken imports" count={s.broken_imports.length} empty="Every import still resolves.">
        {s.broken_imports.map((b) => (
          <div key={`${b.file}:${b.spec}`}><Mono>{b.file}:{b.line}</Mono> <Mono className="text-red-700 dark:text-red-400">{b.spec}</Mono></div>
        ))}
      </Section>
      <Section title="New import cycles" count={s.new_cycles.length} empty="No new circular dependencies.">
        {s.new_cycles.map((c, i) => <Mono key={i} className="block">{c.join(" → ")}</Mono>)}
      </Section>
      <Section title="Deleted but still imported" count={s.deleted_with_dependents.length} empty="Nothing removed is still in use.">
        {s.deleted_with_dependents.map((d) => (
          <div key={d.path}><Mono className="font-medium">{d.path}</Mono> <span className="text-xs text-muted-foreground">used by {d.dependents.join(", ")}</span></div>
        ))}
      </Section>
      <Section title="Complexity increases" count={s.complexity_increases.length} empty="No function got notably more complex.">
        {s.complexity_increases.map((c) => (
          <div key={`${c.path}:${c.function}`} className="flex justify-between gap-2">
            <Mono>{c.path} · {c.function}</Mono>
            <span className="shrink-0 font-mono text-xs">{c.before} → {c.after}</span>
          </div>
        ))}
      </Section>
      <Section title="New dependencies" count={s.edges_added.length} empty="The change adds no new imports between modules.">
        {s.edges_added.map((e) => <Mono key={`${e.source}>${e.target}`} className="block">{e.source} → {e.target}</Mono>)}
      </Section>
      <Section title="Removed dependencies" count={s.edges_removed.length} empty="No imports removed.">
        {s.edges_removed.map((e) => <Mono key={`${e.source}>${e.target}`} className="block">{e.source} → {e.target}</Mono>)}
      </Section>
    </div>
  );
}

function Report({ a, r }: { a: ImpactAnalysisDetail; r: ImpactReport }) {
  const reviewers = r.ownership.suggested_reviewers;
  const fam = r.ownership.familiarity;
  return (
    <div className="space-y-4">
      <Overview r={r} />
      <Tiles r={r} />
      <Tabs defaultValue="findings">
        <TabsList className="h-auto flex-wrap">
          <TabsTrigger value="findings">Findings ({r.recommendations.length})</TabsTrigger>
          <TabsTrigger value="blast">Blast radius</TabsTrigger>
          <TabsTrigger value="cochange">Forgotten files ({r.summary.missing_cochanges})</TabsTrigger>
          <TabsTrigger value="tests">Test impact</TabsTrigger>
          <TabsTrigger value="hotspots">Hotspots</TabsTrigger>
          <TabsTrigger value="files">Files ({r.changed_files.length})</TabsTrigger>
          <TabsTrigger value="structure">Structure</TabsTrigger>
        </TabsList>
        <TabsContent value="findings" className="grid gap-4 lg:grid-cols-[1fr_18rem]">
          <RecommendationList items={r.recommendations} />
          <Card className="h-fit">
            <CardHeader className="pb-2"><CardTitle className="text-sm">People</CardTitle></CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div>
                <div className="text-xs text-muted-foreground">Authors</div>
                <div>{r.ownership.authors.join(", ") || a.author || "-"}</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground">Familiarity with the changed code</div>
                <div>{fam == null ? "unknown" : `${Math.round(fam * 100)}% of changed lines`}</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground">Suggested reviewers</div>
                {reviewers.length === 0 ? <div>-</div> : reviewers.map((rv) => <div key={rv.name}>{rv.name} <span className="text-xs text-muted-foreground">({rv.files} file{rv.files > 1 ? "s" : ""})</span></div>)}
              </div>
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="blast"><BlastTab r={r} /></TabsContent>
        <TabsContent value="cochange"><CoChangeTab r={r} /></TabsContent>
        <TabsContent value="tests"><TestsTab r={r} /></TabsContent>
        <TabsContent value="hotspots"><HotspotsTab r={r} /></TabsContent>
        <TabsContent value="files"><FilesTab r={r} /></TabsContent>
        <TabsContent value="structure"><StructureTab r={r} /></TabsContent>
      </Tabs>
      <p className="text-xs text-muted-foreground">
        Analysed {r.summary.graph_files} source files ({Object.entries(r.stats.languages).map(([k, v]) => `${v} ${k}`).join(", ")}) and{" "}
        {r.summary.history_commits} commits in {a.duration_ms != null ? `${(a.duration_ms / 1000).toFixed(1)}s` : "-"} · merge base{" "}
        <Mono>{shortSha(r.merge_base_sha)}</Mono> · completed {formatDateTime(a.completed_at)} · deterministic: no LLM involved.
      </p>
    </div>
  );
}

export function BlastRadiusReportPage() {
  const { analysisId } = useParams<{ analysisId: string }>();
  const { data: a, isLoading, error, refetch } = useImpactAnalysis(analysisId);
  useDocumentTitle(`Blast Radius - ${a?.title ?? (analysisId ? shortId(analysisId) : "")}`);

  if (isLoading) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-8 w-80" />
        <Skeleton className="h-48 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }
  if (error || !a) return <ErrorCard error={error} onRetry={() => void refetch()} />;

  return (
    <div className="space-y-4">
      <Header a={a} />
      {ACTIVE_STATUSES.has(a.status) ? (
        <Pending status={a.status} />
      ) : a.status === "failed" || !a.report ? (
        <Card>
          <CardContent className="flex items-start gap-3 p-5">
            <XCircle className="mt-0.5 size-5 shrink-0 text-red-600" />
            <div>
              <div className="font-medium">Analysis failed</div>
              <p className="mt-1 break-words text-sm text-muted-foreground">{a.error ?? "Unknown error"}</p>
            </div>
          </CardContent>
        </Card>
      ) : (
        <Report a={a} r={a.report} />
      )}
    </div>
  );
}
