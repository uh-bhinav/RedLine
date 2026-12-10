import { FlaskConical, GitCompare, GitPullRequest, Loader2, Network, Radar, Search, Users } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { RiskBadge } from "@/components/impact/RiskVisuals";
import { EmptyState } from "@/components/EmptyState";
import { ErrorCard } from "@/components/ErrorCard";
import { RoleGate } from "@/components/RoleGate";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { useCreateImpactAnalysis, useImpactAnalyses } from "@/hooks/useImpact";
import { ApiError } from "@/lib/apiClient";
import type { ImpactAnalysisCreate, ImpactAnalysisSummary } from "@/lib/impact";
import { ACTIVE_STATUSES, cn, timeAgo } from "@/lib/utils";

const EXAMPLES: { label: string; payload: ImpactAnalysisCreate }[] = [
  { label: "RedLine PR #11", payload: { repo_url: "https://github.com/uh-bhinav/RedLine", pr_number: 11 } },
  { label: "Flask PR #6096", payload: { repo_url: "https://github.com/pallets/flask", pr_number: 6096 } },
  { label: "Flask PR #6133", payload: { repo_url: "https://github.com/pallets/flask", pr_number: 6133 } },
];

const PILLARS = [
  { icon: Network, title: "Blast radius", text: "Every module that transitively imports what changed, Python and TypeScript." },
  { icon: Search, title: "Forgotten files", text: "Files that historically change together, flagged when one is missing." },
  { icon: FlaskConical, title: "Test impact", text: "Only the tests that can observe the change, and the code no test reaches." },
  { icon: Users, title: "Ownership", text: "Hotspots, bus factor, author familiarity and the right reviewers." },
];

function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    try {
      const body = JSON.parse(err.message);
      if (typeof body.detail === "string") return body.detail;
      if (Array.isArray(body.detail)) return body.detail.map((d: { msg: string }) => d.msg.replace(/^Value error, /, "")).join("; ");
    } catch {
      /* not JSON */
    }
    return err.message;
  }
  return err instanceof Error ? err.message : "Something went wrong";
}

function NewAnalysisForm() {
  const [mode, setMode] = useState<"pr" | "range">("pr");
  const [repoUrl, setRepoUrl] = useState("");
  const [pr, setPr] = useState("");
  const [baseRef, setBaseRef] = useState("");
  const [headRef, setHeadRef] = useState("");
  const create = useCreateImpactAnalysis();
  const navigate = useNavigate();

  const submit = (payload: ImpactAnalysisCreate) =>
    create.mutate(payload, {
      onSuccess: (a) => {
        toast.success("Analysis started");
        navigate(`/blast-radius/${a.id}`);
      },
      onError: (err) => toast.error(errorMessage(err)),
    });

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (mode === "pr") submit({ repo_url: repoUrl.trim(), pr_number: Number(pr) });
    else submit({ repo_url: repoUrl.trim(), base_ref: baseRef.trim(), head_ref: headRef.trim() });
  };

  const valid = repoUrl.trim() !== "" && (mode === "pr" ? Number(pr) > 0 : baseRef.trim() !== "" && headRef.trim() !== "");

  return (
    <Card>
      <CardContent className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold">Analyse a change</h2>
          <div className="inline-flex rounded-md border p-0.5 text-sm" role="tablist" aria-label="Change type">
            {(
              [
                ["pr", "Pull request", GitPullRequest],
                ["range", "Compare refs", GitCompare],
              ] as const
            ).map(([key, label, Icon]) => (
              <button
                key={key}
                type="button"
                role="tab"
                aria-selected={mode === key}
                onClick={() => setMode(key)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded px-2.5 py-1 transition-colors",
                  mode === key ? "bg-muted font-medium" : "text-muted-foreground hover:text-foreground",
                )}
              >
                <Icon className="size-3.5" /> {label}
              </button>
            ))}
          </div>
        </div>
        <form onSubmit={onSubmit} className="grid gap-3 sm:grid-cols-[1fr_auto]">
          <div className={cn("grid gap-3", mode === "pr" ? "sm:grid-cols-[1fr_8rem]" : "sm:grid-cols-[1fr_9rem_9rem]")}>
            <div className="space-y-1.5">
              <Label htmlFor="br-repo">Public GitHub repository</Label>
              <Input id="br-repo" placeholder="https://github.com/owner/repo" value={repoUrl} onChange={(e) => setRepoUrl(e.target.value)} />
            </div>
            {mode === "pr" ? (
              <div className="space-y-1.5">
                <Label htmlFor="br-pr">PR number</Label>
                <Input id="br-pr" inputMode="numeric" placeholder="123" value={pr} onChange={(e) => setPr(e.target.value.replace(/\D/g, ""))} />
              </div>
            ) : (
              <>
                <div className="space-y-1.5">
                  <Label htmlFor="br-base">Base</Label>
                  <Input id="br-base" placeholder="main" value={baseRef} onChange={(e) => setBaseRef(e.target.value)} />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="br-head">Head</Label>
                  <Input id="br-head" placeholder="feature/x" value={headRef} onChange={(e) => setHeadRef(e.target.value)} />
                </div>
              </>
            )}
          </div>
          <Button type="submit" className="self-end" disabled={!valid || create.isPending}>
            {create.isPending ? <Loader2 className="size-4 animate-spin" /> : <Radar className="size-4" />}
            Analyse
          </Button>
        </form>
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <span>Try:</span>
          {EXAMPLES.map((ex) => (
            <button
              key={ex.label}
              type="button"
              disabled={create.isPending}
              onClick={() => submit(ex.payload)}
              className="rounded-full border px-2.5 py-0.5 transition-colors hover:bg-muted hover:text-foreground"
            >
              {ex.label}
            </button>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function changeLabel(a: ImpactAnalysisSummary) {
  return a.mode === "pull_request" ? `#${a.pr_number}` : `${a.base_ref ?? "?"}…${a.head_ref ?? "?"}`;
}

function AnalysesTable({ data }: { data: ImpactAnalysisSummary[] }) {
  const navigate = useNavigate();
  return (
    <div className="overflow-x-auto rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Change</TableHead>
            <TableHead>Repository</TableHead>
            <TableHead>Risk</TableHead>
            <TableHead className="text-right">Files</TableHead>
            <TableHead className="text-right">Affected</TableHead>
            <TableHead className="text-right">Forgotten</TableHead>
            <TableHead>When</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.map((a) => (
            <TableRow key={a.id} className="cursor-pointer" onClick={() => navigate(`/blast-radius/${a.id}`)}>
              <TableCell className="max-w-[22rem]">
                <Link to={`/blast-radius/${a.id}`} onClick={(e) => e.stopPropagation()} className="block truncate font-medium hover:underline">
                  {a.title ?? changeLabel(a)}
                </Link>
                <span className="font-mono text-xs text-muted-foreground">
                  {changeLabel(a)}
                  {a.author ? ` · ${a.author}` : ""}
                </span>
              </TableCell>
              <TableCell className="font-mono text-xs">{a.repo}</TableCell>
              <TableCell>
                {ACTIVE_STATUSES.has(a.status) ? (
                  <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                    <Loader2 className="size-3.5 animate-spin" /> {a.status === "pending" ? "Queued" : "Analysing"}
                  </span>
                ) : a.status === "failed" ? (
                  <span className="text-xs font-medium text-red-600 dark:text-red-400">Failed</span>
                ) : (
                  <RiskBadge level={a.risk_level} score={a.risk_score} />
                )}
              </TableCell>
              <TableCell className="text-right tabular-nums">{a.files_changed ?? "-"}</TableCell>
              <TableCell className="text-right tabular-nums">{a.affected_files ?? "-"}</TableCell>
              <TableCell className="text-right tabular-nums">{a.missing_cochanges ?? "-"}</TableCell>
              <TableCell className="whitespace-nowrap text-xs text-muted-foreground">{timeAgo(a.created_at)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

export function BlastRadiusPage() {
  useDocumentTitle("Blast Radius");
  const { data, isLoading, error, refetch } = useImpactAnalyses();

  return (
    <div className="space-y-5">
      <div className="flex items-start gap-3">
        <div className="rounded-lg bg-brand/10 p-2 text-brand">
          <Radar className="size-6" aria-hidden />
        </div>
        <div>
          <h1 className="text-xl font-semibold">Blast Radius</h1>
          <p className="max-w-3xl text-sm text-muted-foreground">
            Know what a change will hit before you merge it. Blast Radius reads a repository's code and history to show what a pull
            request affects, which files the author probably forgot, which tests matter and how risky it is to ship. It's fully
            deterministic, with no AI involved.
          </p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {PILLARS.map(({ icon: Icon, title, text }) => (
          <div key={title} className="rounded-lg border p-3">
            <div className="flex items-center gap-2 text-sm font-medium">
              <Icon className="size-4 text-brand" aria-hidden /> {title}
            </div>
            <p className="mt-1 text-xs text-muted-foreground">{text}</p>
          </div>
        ))}
      </div>

      <RoleGate allow={["admin", "developer"]}>
        <NewAnalysisForm />
      </RoleGate>

      <div className="space-y-2">
        <h2 className="font-semibold">Recent analyses</h2>
        {isLoading ? (
          <div className="space-y-2">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : error ? (
          <ErrorCard error={error} onRetry={() => void refetch()} />
        ) : !data || data.length === 0 ? (
          <EmptyState icon={Radar} title="No analyses yet" description="Paste a GitHub pull request above, or try one of the examples." />
        ) : (
          <AnalysesTable data={data} />
        )}
      </div>
    </div>
  );
}
