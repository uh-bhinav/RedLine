import { AlertOctagon, AlertTriangle, CheckCircle2, Info, ShieldAlert } from "lucide-react";
import { PolarAngleAxis, RadialBar, RadialBarChart } from "recharts";
import { AnimatedNumber } from "@/components/AnimatedNumber";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { RISK_STYLE, type Recommendation, type RiskFactor, type RiskLevel } from "@/lib/impact";
import { cn } from "@/lib/utils";

const LEVEL_ICON = { low: CheckCircle2, medium: AlertTriangle, high: ShieldAlert, critical: AlertOctagon };

/** Risk level as icon + text label (never colour alone). */
export function RiskBadge({ level, score, className }: { level: RiskLevel | null; score?: number | null; className?: string }) {
  if (!level) return <span className="text-xs text-muted-foreground">-</span>;
  const s = RISK_STYLE[level];
  const Icon = LEVEL_ICON[level];
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium", s.bg, s.text, className)}>
      <Icon className="size-3.5" aria-hidden />
      {s.label}
      {score != null && <span className="tabular-nums opacity-80">· {score}</span>}
    </span>
  );
}

/** 270° gauge of the 0..100 risk score, coloured by its level. */
export function RiskGauge({ score, level, size = 132 }: { score: number; level: RiskLevel; size?: number }) {
  const color = RISK_STYLE[level].hex;
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} role="img" aria-label={`Risk score ${score} of 100, ${level}`}>
      <RadialBarChart width={size} height={size} innerRadius="78%" outerRadius="100%" data={[{ v: score }]} startAngle={225} endAngle={-45}>
        <PolarAngleAxis type="number" domain={[0, 100]} tick={false} angleAxisId={0} />
        <RadialBar dataKey="v" angleAxisId={0} cornerRadius={8} fill={color} background={{ fill: "hsl(var(--muted))" }} isAnimationActive animationDuration={900} />
      </RadialBarChart>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-3xl font-semibold tabular-nums">
          <AnimatedNumber value={score} />
        </span>
        <span className="text-[11px] uppercase tracking-wide text-muted-foreground">of 100</span>
      </div>
    </div>
  );
}

/**
 * Factor breakdown: one row per factor, bar = points earned against the
 * factor's weight (single hue: magnitude, not identity). Hover for evidence.
 */
export function RiskFactorBars({ factors }: { factors: RiskFactor[] }) {
  return (
    <div className="space-y-2.5">
      {factors.map((f) => (
        <Tooltip key={f.key}>
          <TooltipTrigger asChild>
            <div className="grid cursor-default grid-cols-[9.5rem_1fr_3.5rem] items-center gap-3 rounded-md px-1 py-0.5 hover:bg-muted/50">
              <span className="truncate text-sm">{f.label}</span>
              <div className="relative h-2 overflow-hidden rounded-full bg-muted" aria-hidden>
                <div
                  className="absolute inset-y-0 left-0 rounded-full bg-brand transition-[width] duration-700"
                  style={{ width: `${Math.max(f.value * 100, f.value > 0 ? 3 : 0)}%` }}
                />
              </div>
              <span className="text-right text-xs tabular-nums text-muted-foreground">
                <span className="font-medium text-foreground">{f.points}</span>/{f.weight}
              </span>
            </div>
          </TooltipTrigger>
          <TooltipContent side="top" className="max-w-sm">
            {f.detail}
          </TooltipContent>
        </Tooltip>
      ))}
    </div>
  );
}

const SEV_STYLE: Record<Recommendation["severity"], { icon: typeof Info; cls: string; label: string }> = {
  critical: { icon: AlertOctagon, cls: "text-red-600 dark:text-red-400", label: "Critical" },
  high: { icon: ShieldAlert, cls: "text-orange-600 dark:text-orange-400", label: "High" },
  medium: { icon: AlertTriangle, cls: "text-amber-600 dark:text-amber-400", label: "Medium" },
  low: { icon: Info, cls: "text-muted-foreground", label: "Low" },
  info: { icon: Info, cls: "text-brand", label: "Info" },
};

export function RecommendationList({ items }: { items: Recommendation[] }) {
  return (
    <ul className="divide-y rounded-lg border">
      {items.map((r, i) => {
        const s = SEV_STYLE[r.severity];
        const Icon = s.icon;
        return (
          <li key={i} className="flex gap-3 p-3">
            <Icon className={cn("mt-0.5 size-4 shrink-0", s.cls)} aria-hidden />
            <div className="min-w-0">
              <div className="flex flex-wrap items-baseline gap-x-2">
                <span className="break-all text-sm font-medium">{r.title}</span>
                <span className={cn("text-[11px] font-medium uppercase tracking-wide", s.cls)}>{s.label}</span>
              </div>
              <p className="mt-0.5 break-words text-sm text-muted-foreground">{r.detail}</p>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
