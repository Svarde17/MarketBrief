import { useState } from "react";
import type { PricePoint } from "../api/companies";

interface PriceChartProps {
  points: PricePoint[];
  currency: string;
}

export function PriceChart({ points, currency }: PriceChartProps) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  if (points.length === 0) {
    return null;
  }

  const width = 680;
  const height = 240;
  const padLeft = 58;
  const padRight = 16;
  const padTop = 18;
  const padBottom = 30;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const closes = points.map((p) => p.close);
  const minVal = Math.min(...closes);
  const maxVal = Math.max(...closes);
  const span = maxVal - minVal || 1;

  const coords = points.map((p, i) => {
    const x =
      points.length === 1
        ? padLeft + plotW / 2
        : padLeft + (i / (points.length - 1)) * plotW;
    const y = padTop + plotH - ((p.close - minVal) / span) * plotH;
    return { x, y, point: p };
  });

  const linePath = coords
    .map((c, i) => `${i === 0 ? "M" : "L"}${c.x.toFixed(1)},${c.y.toFixed(1)}`)
    .join(" ");

  const areaPath = `${linePath} L${coords[coords.length - 1].x.toFixed(1)},${(
    padTop + plotH
  ).toFixed(1)} L${coords[0].x.toFixed(1)},${(padTop + plotH).toFixed(1)} Z`;

  const activeCoord = hoverIdx !== null ? coords[hoverIdx] : coords[coords.length - 1];
  const yTicks = [maxVal, minVal + span / 2, minVal];

  return (
    <div className="chart-widget">
      <div className="chart-tooltip-bar">
        <span className="chart-tooltip-date">{activeCoord.point.date}</span>
        <span className="chart-tooltip-nums">
          Close <strong>{activeCoord.point.close.toFixed(2)} {currency}</strong>
          {" · "}H {activeCoord.point.high.toFixed(2)}
          {" · "}L {activeCoord.point.low.toFixed(2)}
        </span>
      </div>

      <svg
        className="chart-svg"
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Historical closing price chart"
        onMouseLeave={() => setHoverIdx(null)}
      >
        <defs>
          <linearGradient id="mbCreamGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#F6EFE2" stopOpacity="0.24" />
            <stop offset="100%" stopColor="#F6EFE2" stopOpacity="0.01" />
          </linearGradient>
        </defs>

        {yTicks.map((tick, idx) => {
          const y = padTop + (idx / 2) * plotH;
          return (
            <g key={idx}>
              <line
                x1={padLeft}
                y1={y}
                x2={width - padRight}
                y2={y}
                stroke="rgba(246, 239, 226, 0.12)"
                strokeDasharray="3 4"
              />
              <text
                x={padLeft - 8}
                y={y + 4}
                textAnchor="end"
                fill="#B8B0A2"
                fontSize="11"
                fontFamily="JetBrains Mono, monospace"
              >
                {tick.toFixed(2)}
              </text>
            </g>
          );
        })}

        <path d={areaPath} fill="url(#mbCreamGrad)" />
        <path
          d={linePath}
          fill="none"
          stroke="#F6EFE2"
          strokeWidth="2.2"
          strokeLinejoin="round"
          strokeLinecap="round"
        />

        <line
          x1={activeCoord.x}
          y1={padTop}
          x2={activeCoord.x}
          y2={padTop + plotH}
          stroke="rgba(246, 239, 226, 0.28)"
          strokeWidth="1"
        />
        <circle
          cx={activeCoord.x}
          cy={activeCoord.y}
          r="4.5"
          fill="#F6EFE2"
          stroke="#0B1120"
          strokeWidth="2"
        />

        {coords.map((c, idx) => {
          const sliceW = plotW / Math.max(coords.length, 1);
          return (
            <rect
              key={c.point.date}
              x={c.x - sliceW / 2}
              y={padTop}
              width={sliceW}
              height={plotH}
              fill="transparent"
              onMouseEnter={() => setHoverIdx(idx)}
            />
          );
        })}

        <text
          x={padLeft}
          y={height - 6}
          fill="#B8B0A2"
          fontSize="11"
          fontFamily="JetBrains Mono, monospace"
        >
          {points[0].date}
        </text>
        <text
          x={width - padRight}
          y={height - 6}
          textAnchor="end"
          fill="#B8B0A2"
          fontSize="11"
          fontFamily="JetBrains Mono, monospace"
        >
          {points[points.length - 1].date}
        </text>
      </svg>
    </div>
  );
}
