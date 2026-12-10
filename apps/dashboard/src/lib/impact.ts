/**
 * Blast Radius (change-impact analysis) types.
 *
 * The API envelope mirrors apps/api/schemas/impact.py; the report mirrors the
 * engine's JSON (apps/api/services/impact/engine.py, schema_version 1). The
 * report is stored as an immutable JSONB snapshot, so it is typed here by
 * hand rather than generated from OpenAPI (where it is an opaque object).
 */

export type RiskLevel = "low" | "medium" | "high" | "critical";

export interface ImpactAnalysisSummary {
  id: string;
  repository_id: string;
  repo: string;
  repo_url: string;
  mode: "pull_request" | "range";
  pr_number: number | null;
  base_ref: string | null;
  head_ref: string | null;
  status: "pending" | "running" | "completed" | "failed";
  triggered_by: string;
  title: string | null;
  author: string | null;
  pr_url: string | null;
  base_sha: string | null;
  head_sha: string | null;
  risk_score: number | null;
  risk_level: RiskLevel | null;
  files_changed: number | null;
  affected_files: number | null;
  missing_cochanges: number | null;
  error: string | null;
  duration_ms: number | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface ImpactAnalysisDetail extends ImpactAnalysisSummary {
  report: ImpactReport | null;
}

export interface ImpactAnalysisCreate {
  repo_url: string;
  pr_number?: number;
  base_ref?: string;
  head_ref?: string;
}

export interface ImpactRepository {
  id: string;
  url: string;
  repo: string;
  analyses: number;
  last_analyzed_at: string | null;
  created_at: string;
}

export interface RiskFactor {
  key: string;
  label: string;
  weight: number;
  value: number;
  points: number;
  detail: string;
}

export interface ChangedFileRow {
  path: string;
  old_path: string | null;
  status: "A" | "M" | "D" | "R" | "C" | "T";
  language: string | null;
  added: number;
  deleted: number;
  binary: boolean;
  generated: boolean;
  is_test: boolean;
  complexity_before: number | null;
  complexity_after: number | null;
  complexity_delta: number | null;
  hotspot_score: number;
  churn_commits: number;
  direct_dependents: number;
  transitive_dependents: number;
  covering_tests: number;
  owners?: { name: string; commits: number; share: number }[];
  bus_factor?: number;
  author_familiar?: boolean | null;
  new_file?: boolean;
}

export interface AffectedModule {
  path: string;
  depth: number;
  via: string;
  is_test: boolean;
}

export interface GraphNode {
  id: string;
  depth: number;
  /** The module one hop closer to the change that pulls this one in (null for changed files). */
  via?: string | null;
  changed: boolean;
  is_test: boolean;
  language: string | null;
}

export interface MissingCoChange {
  path: string;
  confidence: number;
  support: number;
  lift: number;
  hidden_coupling: boolean;
  because: { source: string; confidence: number; support: number; lift: number }[];
  examples: { sha: string; subject: string }[];
}

export interface HotspotPoint {
  path: string;
  churn: number;
  complexity: number;
  score: number;
  changed: boolean;
}

export interface Recommendation {
  severity: "critical" | "high" | "medium" | "low" | "info";
  title: string;
  detail: string;
}

export interface ImpactReport {
  schema_version: number;
  base_sha: string;
  head_sha: string;
  merge_base_sha: string;
  risk: { score: number; level: RiskLevel; factors: RiskFactor[] };
  summary: {
    files_changed: number;
    lines_added: number;
    lines_deleted: number;
    graph_files: number;
    affected_files: number;
    direct_dependents: number;
    blast_radius_pct: number;
    production_files: number;
    production_affected: number;
    tests_selected: number;
    tests_total: number;
    untested_changes: number;
    missing_cochanges: number;
    hotspots_touched: number;
    new_cycles: number;
    broken_imports: number;
    history_commits: number;
    authors: string[];
  };
  changed_files: ChangedFileRow[];
  blast_radius: {
    affected: AffectedModule[];
    affected_total: number;
    surfaces: string[];
    graph: { nodes: GraphNode[]; edges: { source: string; target: string }[]; truncated: boolean };
  };
  cochange: {
    missing: MissingCoChange[];
    satisfied: { source: string; target: string; confidence: number; support: number }[];
    missing_total: number;
  };
  tests: {
    selected: { path: string; reasons: string[] }[];
    selected_count: number;
    total_tests: number;
    reduction_pct: number;
    untested_changes: string[];
    commands: Record<string, string>;
  };
  hotspots: { points: HotspotPoint[]; top: HotspotPoint[] };
  ownership: {
    suggested_reviewers: { name: string; files: number; weight: number }[];
    familiarity: number | null;
    authors: string[];
  };
  structure: {
    new_cycles: string[][];
    broken_imports: { file: string; spec: string; line: number }[];
    deleted_with_dependents: { path: string; dependents: string[] }[];
    edges_added: { source: string; target: string }[];
    edges_removed: { source: string; target: string }[];
    complexity_increases: { path: string; function: string; before: number; after: number }[];
  };
  recommendations: Recommendation[];
  stats: { durations_ms: Record<string, number>; parse_errors: number; languages: Record<string, number> };
}

/** Status palette (design tokens) per risk level -- always shown with a text label. */
export const RISK_STYLE: Record<RiskLevel, { text: string; bg: string; hex: string; label: string }> = {
  low: { text: "text-green-700 dark:text-green-400", bg: "bg-green-500/10 border-green-500/30", hex: "#16a34a", label: "Low" },
  medium: { text: "text-amber-700 dark:text-amber-400", bg: "bg-amber-500/10 border-amber-500/30", hex: "#d97706", label: "Medium" },
  high: { text: "text-orange-700 dark:text-orange-400", bg: "bg-orange-500/10 border-orange-500/30", hex: "#ea580c", label: "High" },
  critical: { text: "text-red-700 dark:text-red-400", bg: "bg-red-500/10 border-red-500/30", hex: "#dc2626", label: "Critical" },
};

export function shortSha(sha: string | null | undefined): string {
  return sha ? sha.slice(0, 7) : "-";
}

export function baseName(path: string): string {
  const i = path.lastIndexOf("/");
  return i === -1 ? path : path.slice(i + 1);
}

/** Short, unambiguous node label: package entry files get their folder. */
export function nodeLabel(path: string): string {
  const name = baseName(path);
  if (name === "__init__.py" || /^index\.[cm]?[jt]sx?$/.test(name) || name === "conftest.py") {
    const dir = baseName(dirName(path));
    return dir ? `${dir}/${name}` : name;
  }
  return name;
}

export function dirName(path: string): string {
  const i = path.lastIndexOf("/");
  return i === -1 ? "" : path.slice(0, i);
}

/**
 * Layered layout for the blast-radius graph: column = import distance from
 * the change (0 = changed files), rows sorted by directory so related modules
 * sit together. Pure + deterministic, so it is unit-tested.
 */
export function layoutGraph(
  nodes: GraphNode[],
  opts: { colWidth: number; rowHeight: number; padX: number; padY: number },
): { positions: Map<string, { x: number; y: number }>; width: number; height: number; columns: number } {
  const byDepth = new Map<number, GraphNode[]>();
  for (const n of nodes) {
    const list = byDepth.get(n.depth) ?? [];
    list.push(n);
    byDepth.set(n.depth, list);
  }
  const depths = [...byDepth.keys()].sort((a, b) => a - b);
  const positions = new Map<string, { x: number; y: number }>();
  let maxRows = 0;
  depths.forEach((depth, col) => {
    const list = byDepth.get(depth)!;
    list.sort((a, b) => dirName(a.id).localeCompare(dirName(b.id)) || a.id.localeCompare(b.id));
    maxRows = Math.max(maxRows, list.length);
    list.forEach((n, row) => {
      positions.set(n.id, { x: opts.padX + col * opts.colWidth, y: opts.padY + row * opts.rowHeight });
    });
  });
  return {
    positions,
    width: opts.padX * 2 + Math.max(depths.length - 1, 0) * opts.colWidth,
    height: opts.padY * 2 + Math.max(maxRows - 1, 0) * opts.rowHeight,
    columns: depths.length,
  };
}
