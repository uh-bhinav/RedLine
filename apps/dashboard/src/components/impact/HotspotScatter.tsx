import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import type { HotspotPoint } from "@/lib/impact";

/**
 * Churn (x) vs complexity (y), one dot per source file. Files touched by
 * this change are drawn in the brand colour with a surface ring; the rest
 * recede to grey. Top-right = hotspot: frequently changed AND complex.
 */
function Tip({ active, payload }: { active?: boolean; payload?: { payload: HotspotPoint }[] }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="max-w-xs rounded-md border bg-popover px-3 py-2 text-xs shadow-md">
      <div className="break-all font-mono font-medium">{p.path}</div>
      <div className="mt-1 grid grid-cols-2 gap-x-3 text-muted-foreground">
        <span>Commits</span>
        <span className="text-right tabular-nums text-foreground">{p.churn}</span>
        <span>Complexity</span>
        <span className="text-right tabular-nums text-foreground">{p.complexity}</span>
        <span>Hotspot score</span>
        <span className="text-right tabular-nums text-foreground">{p.score.toFixed(2)}</span>
      </div>
      {p.changed && <div className="mt-1 font-medium text-brand">Changed in this PR</div>}
    </div>
  );
}

export function HotspotScatter({ points }: { points: HotspotPoint[] }) {
  if (points.length < 3) {
    return (
      <p className="py-8 text-center text-sm text-muted-foreground">
        Not enough commit history to rank hotspots (a file needs at least 2 non-bulk commits).
      </p>
    );
  }
  const others = points.filter((p) => !p.changed);
  const changed = points.filter((p) => p.changed);
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-4 text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-full bg-brand" /> Changed in this PR
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-full bg-muted-foreground/40" /> Other files
        </span>
        <span className="ml-auto">Top-right = changes often and is complex</span>
      </div>
      <div className="h-80 w-full">
        <ResponsiveContainer>
          <ScatterChart margin={{ top: 8, right: 16, bottom: 24, left: 4 }}>
            <CartesianGrid stroke="hsl(var(--border))" strokeDasharray="2 4" />
            <XAxis
              type="number"
              dataKey="churn"
              name="Commits"
              scale="sqrt"
              domain={[0, "dataMax"]}
              tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
              stroke="hsl(var(--border))"
              label={{ value: "Commits (churn)", position: "insideBottom", offset: -14, fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            />
            <YAxis
              type="number"
              dataKey="complexity"
              name="Complexity"
              scale="sqrt"
              domain={[0, "dataMax"]}
              tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
              stroke="hsl(var(--border))"
              width={44}
            />
            <ZAxis range={[64, 64]} />
            <Tooltip content={<Tip />} cursor={{ strokeDasharray: "3 3" }} />
            <Scatter data={others} fill="hsl(var(--muted-foreground))" fillOpacity={0.35} isAnimationActive={false} />
            <Scatter data={changed} fill="hsl(var(--brand))" stroke="hsl(var(--card))" strokeWidth={2} isAnimationActive={false} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
