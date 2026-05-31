"use client";

/**
 * Minimal SVG sparkline. Renders the path itself plus a faint area fill
 * underneath. Accepts values in chronological order (oldest → newest).
 */
export default function Sparkline({
  values,
  color = "#facc15",
  width = 120,
  height = 32,
  strokeWidth = 1.5,
}: {
  values: number[];
  color?: string;
  width?: number;
  height?: number;
  strokeWidth?: number;
}) {
  if (values.length === 0) {
    return <svg width={width} height={height} />;
  }

  const max = Math.max(...values, 0.0001);
  const min = Math.min(...values, 0);
  const range = max - min || 1;
  const n = values.length;

  const points = values.map((v, i) => {
    const x = n === 1 ? width / 2 : (i / (n - 1)) * width;
    const y = height - ((v - min) / range) * (height - 2) - 1;
    return [x, y] as const;
  });

  const path = points
    .map(([x, y], i) => (i === 0 ? `M ${x} ${y}` : `L ${x} ${y}`))
    .join(" ");

  const area =
    `M ${points[0][0]} ${height} ` +
    points.map(([x, y]) => `L ${x} ${y}`).join(" ") +
    ` L ${points[n - 1][0]} ${height} Z`;

  // Hex color → rgba helper for area fill
  const hex = color.replace("#", "");
  const r = parseInt(hex.slice(0, 2), 16);
  const g = parseInt(hex.slice(2, 4), 16);
  const b = parseInt(hex.slice(4, 6), 16);
  const areaFill = `rgba(${r}, ${g}, ${b}, 0.18)`;

  return (
    <svg width={width} height={height} className="block">
      <path d={area} fill={areaFill} />
      <path
        d={path}
        fill="none"
        stroke={color}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* dot on last point */}
      <circle
        cx={points[n - 1][0]}
        cy={points[n - 1][1]}
        r={2}
        fill={color}
      />
    </svg>
  );
}
