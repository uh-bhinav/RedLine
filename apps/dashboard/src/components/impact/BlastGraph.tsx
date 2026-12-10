import { useMemo, useState } from "react";
import { layoutGraph, nodeLabel, type GraphNode } from "@/lib/impact";
import { cn } from "@/lib/utils";

const COL = 250;
const ROW = 34;
const PAD_X = 16;
const PAD_Y = 22;
const NODE_W = 200;
const NODE_H = 24;

/** Sequential single hue: the change is darkest, each import hop lighter. */
const DEPTH_FILL = ["hsl(var(--brand))", "hsl(var(--brand) / 0.55)", "hsl(var(--brand) / 0.32)", "hsl(var(--brand) / 0.18)"];
const DEPTH_TEXT = ["hsl(var(--brand-foreground))", "hsl(var(--foreground))", "hsl(var(--foreground))", "hsl(var(--foreground))"];
const COLUMN_LABEL = ["Changed", "Direct importers", "2 hops", "3 hops"];

function truncate(s: string, n: number) {
  return s.length > n ? s.slice(0, n - 1) + "…" : s;
}

/**
 * Layered blast-radius graph: column = import distance from the change.
 * Hover a module to trace why it is affected (its edges light up, the rest
 * fades) and see its full path.
 */
export function BlastGraph({
  nodes,
  edges,
  truncated,
}: {
  nodes: GraphNode[];
  edges: { source: string; target: string }[];
  truncated: boolean;
}) {
  const [hover, setHover] = useState<string | null>(null);
  const layout = useMemo(() => layoutGraph(nodes, { colWidth: COL, rowHeight: ROW, padX: PAD_X, padY: PAD_Y }), [nodes]);

  // Default: only the "why is this affected" tree (each module -> the module
  // that pulled it in). Every import edge would be unreadable on real repos;
  // hovering a module reveals all of its edges.
  const treeEdges = useMemo(
    () => nodes.filter((n) => n.via && layout.positions.has(n.via)).map((n) => ({ source: n.id, target: n.via as string })),
    [nodes, layout],
  );
  const shownEdges = useMemo(() => {
    if (!hover) return treeEdges;
    const extra = edges.filter((e) => e.source === hover || e.target === hover);
    const key = (e: { source: string; target: string }) => `${e.source}->${e.target}`;
    const seen = new Set(treeEdges.map(key));
    return [...treeEdges, ...extra.filter((e) => !seen.has(key(e)))];
  }, [hover, edges, treeEdges]);

  const related = useMemo(() => {
    if (!hover) return null;
    const set = new Set([hover]);
    for (const e of edges) {
      if (e.source === hover) set.add(e.target);
      if (e.target === hover) set.add(e.source);
    }
    return set;
  }, [hover, edges]);

  if (nodes.length === 0) {
    return <p className="py-8 text-center text-sm text-muted-foreground">No analysable source files were changed.</p>;
  }

  const width = layout.width + NODE_W;
  const height = layout.height + NODE_H + 12;
  const hovered = hover ? nodes.find((n) => n.id === hover) : undefined;
  const depths = [...new Set(nodes.map((n) => n.depth))].sort((a, b) => a - b);

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {depths.map((d) => (
          <span key={d} className="inline-flex items-center gap-1.5">
            <span className="inline-block size-3 rounded-sm" style={{ background: DEPTH_FILL[Math.min(d, 3)] }} />
            {COLUMN_LABEL[Math.min(d, 3)]}
          </span>
        ))}
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-3 rounded-sm border border-dashed border-foreground/50" /> Test file
        </span>
        {truncated && <span className="ml-auto">Showing the {nodes.length} closest modules</span>}
      </div>
      <div className="relative overflow-auto rounded-lg border bg-card" style={{ maxHeight: 520 }}>
        <svg width={width} height={height} role="img" aria-label="Dependency graph of modules affected by the change">
          {shownEdges.map((e) => {
            const s = layout.positions.get(e.source);
            const t = layout.positions.get(e.target);
            if (!s || !t) return null;
            // importer (source) sits to the right of what it imports (target)
            const x1 = t.x + NODE_W;
            const y1 = t.y + NODE_H / 2;
            const x2 = s.x;
            const y2 = s.y + NODE_H / 2;
            const sameCol = Math.abs(s.x - t.x) < 1;
            const d = sameCol
              ? `M ${t.x + NODE_W} ${y1} C ${t.x + NODE_W + 40} ${y1}, ${s.x + NODE_W + 40} ${y2}, ${s.x + NODE_W} ${y2}`
              : `M ${x1} ${y1} C ${(x1 + x2) / 2} ${y1}, ${(x1 + x2) / 2} ${y2}, ${x2} ${y2}`;
            const lit = hover && (e.source === hover || e.target === hover);
            return (
              <path
                key={`${e.source}->${e.target}`}
                d={d}
                fill="none"
                stroke={lit ? "hsl(var(--brand))" : "hsl(var(--muted-foreground))"}
                strokeOpacity={hover ? (lit ? 0.9 : 0.08) : 0.3}
                strokeWidth={lit ? 2 : 1.25}
              />
            );
          })}
          {nodes.map((n) => {
            const p = layout.positions.get(n.id);
            if (!p) return null;
            const depth = Math.min(n.depth, 3);
            const dim = related && !related.has(n.id);
            return (
              <g
                key={n.id}
                transform={`translate(${p.x}, ${p.y})`}
                onMouseEnter={() => setHover(n.id)}
                onMouseLeave={() => setHover(null)}
                className="cursor-default"
                opacity={dim ? 0.25 : 1}
              >
                <rect
                  width={NODE_W}
                  height={NODE_H}
                  rx={6}
                  fill={DEPTH_FILL[depth]}
                  stroke={n.is_test ? "hsl(var(--foreground) / 0.5)" : "hsl(var(--card))"}
                  strokeDasharray={n.is_test ? "3 2" : undefined}
                  strokeWidth={n.is_test ? 1.25 : 2}
                />
                <text x={10} y={NODE_H / 2 + 4} fontSize={11.5} fill={DEPTH_TEXT[depth]} fontFamily="ui-monospace, monospace">
                  {truncate(nodeLabel(n.id), 27)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className={cn("min-h-5 font-mono text-xs", hovered ? "text-foreground" : "text-muted-foreground")}>
        {hovered
          ? `${hovered.id}  ·  ${hovered.changed ? "changed in this PR" : `${hovered.depth} import hop${hovered.depth > 1 ? "s" : ""} from the change`}`
          : "Lines show why each module is affected. Hover a module to see all of its imports."}
      </div>
    </div>
  );
}
