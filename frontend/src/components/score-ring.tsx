import { cn } from "@/lib/utils";

/** Colour for a 0-100 score: green when good, amber when medium, red when poor. */
export function scoreColor(score: number): string {
  if (score >= 75) return "var(--success)";
  if (score >= 50) return "var(--warning)";
  return "var(--destructive)";
}

interface ScoreRingProps {
  /** 0 to 100, or null when there is no score yet (draws an empty grey ring). */
  value: number | null;
  /** Override the automatic colour, e.g. blue for profile completeness. */
  color?: string;
  size?: number;
  className?: string;
}

/**
 * A circular progress ring with the number in the middle, as on the dashboard mockup.
 * Drawn with two SVG circles: a grey track and a coloured arc whose length is the score.
 */
export function ScoreRing({ value, color, size = 84, className }: ScoreRingProps) {
  const stroke = 9;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const filled = value === null ? 0 : (Math.min(Math.max(value, 0), 100) / 100) * circumference;

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      className={cn("shrink-0", className)}
      role="img"
      aria-label={value === null ? "No score yet" : `Score ${value} out of 100`}
    >
      <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--secondary)" strokeWidth={stroke} />
      {value !== null && (
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={color ?? scoreColor(value)}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${filled} ${circumference}`}
          // Start the arc at 12 o'clock instead of 3 o'clock.
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      )}
      <text
        x="50%"
        y="50%"
        dominantBaseline="central"
        textAnchor="middle"
        className="fill-foreground text-xl font-bold"
      >
        {value === null ? "–" : Math.round(value)}
      </text>
    </svg>
  );
}
