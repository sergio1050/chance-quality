import type { Analysis } from "@/lib/types"

type Heatmap = Analysis["shot_model"]["heatmap"]

function mix(a: number[], b: number[], t: number): string {
  const channels = a.map((channel, index) => Math.round(channel + (b[index] - channel) * t))
  return `rgb(${channels[0]}, ${channels[1]}, ${channels[2]})`
}

function heatColor(probability: number, max: number): string {
  const t = max <= 0 ? 0 : Math.max(0, Math.min(1, probability / max))
  const low = [18, 52, 38]
  const mid = [201, 132, 26]
  const high = [246, 231, 193]
  if (t < 0.5) return mix(low, mid, t / 0.5)
  return mix(mid, high, (t - 0.5) / 0.5)
}

export function PitchMap({ heatmap }: { heatmap: Heatmap }) {
  const max = heatmap.values.reduce((best, row) => Math.max(best, ...row), 0)
  const anchors = [0.05, 0.15, 0.4, max].filter((value, index, all) => {
    return value > 0 && all.findIndex((other) => Math.abs(other - value) < 0.01) === index
  })

  return (
    <figure className="space-y-3">
      <svg
        viewBox="0 0 120 80"
        className="h-auto w-full rounded-md bg-[#163528]"
        role="img"
        aria-labelledby="pitch-title pitch-desc"
      >
        <title id="pitch-title">Model chance quality on the pitch</title>
        <desc id="pitch-desc">{heatmap.description}</desc>
        {heatmap.values.map((row, yIndex) =>
          row.map((probability, xIndex) => (
            <rect
              key={`${xIndex}-${yIndex}`}
              x={heatmap.x0 + xIndex * heatmap.cell}
              y={heatmap.y0 + yIndex * heatmap.cell}
              width={heatmap.cell}
              height={heatmap.cell}
              fill={heatColor(probability, max)}
            />
          )),
        )}
        <g fill="none" stroke="#f4f0e6" strokeWidth="0.35" opacity="0.9">
          <rect x="0.2" y="0.2" width="119.6" height="79.6" />
          <line x1="60" y1="0" x2="60" y2="80" />
          <circle cx="60" cy="40" r="10" />
          <rect x="102" y="18" width="18" height="44" />
          <rect x="114" y="30" width="6" height="20" />
          <circle cx="108" cy="40" r="0.6" fill="#f4f0e6" stroke="none" />
          <path d="M120 36 L122.2 36 L122.2 44 L120 44" />
        </g>
      </svg>
      <figcaption className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
        <span>Low</span>
        {anchors.map((value) => (
          <span key={value} className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-3 w-6 rounded-sm"
              style={{ background: heatColor(value, max) }}
            />
            {(value * 100).toFixed(0)}%
          </span>
        ))}
        <span className="basis-full sm:basis-auto">Attack toward the right. Each cell is the model probability of a goal.</span>
      </figcaption>
    </figure>
  )
}
