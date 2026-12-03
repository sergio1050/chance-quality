"use client"

import { Bar, BarChart, CartesianGrid, ComposedChart, Line, Scatter, XAxis, YAxis } from "recharts"

import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import type { Analysis } from "@/lib/types"

const lossConfig = {
  log_loss: { label: "Log loss", color: "#f4f0e6" },
} satisfies ChartConfig

const shotConfig = {
  model: { label: "This model", color: "#f0a202" },
  distance: { label: "Distance only", color: "#f4f0e6" },
  constant: { label: "Constant rate", color: "#7d9a86" },
  statsbomb: { label: "StatsBomb xG", color: "#d7c4a3" },
} satisfies ChartConfig

const curveConfig = {
  foot: { label: "Foot", color: "#f0a202" },
  head: { label: "Header", color: "#f4f0e6" },
} satisfies ChartConfig

const observedConfig = {
  conversion: { label: "Goals per shot", color: "#f0a202" },
} satisfies ChartConfig

function percentTick(value: number): string {
  return `${Math.round(value * 100)}%`
}

export function MatchLossChart({
  xg,
  shots,
  baseline,
}: {
  xg: number
  shots: number
  baseline: number
}) {
  const data = [
    { name: "xG difference", log_loss: xg },
    { name: "Shot difference", log_loss: shots },
    { name: "Constant rate", log_loss: baseline },
  ]
  return (
    <ChartContainer config={lossConfig} className="aspect-auto h-52 w-full">
      <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16, top: 8, bottom: 8 }}>
        <CartesianGrid horizontal={false} />
        <XAxis type="number" domain={[0, 1.2]} tickFormatter={(value) => Number(value).toFixed(2)} />
        <YAxis type="category" dataKey="name" width={120} tickLine={false} axisLine={false} />
        <ChartTooltip content={<ChartTooltipContent />} />
        <Bar dataKey="log_loss" fill="var(--color-log_loss)" radius={3} barSize={18} />
      </BarChart>
    </ChartContainer>
  )
}

export function ShotLossChart({ metrics }: { metrics: Analysis["shot_model"]["metrics"] }) {
  const data = [
    { name: "This model", log_loss: metrics.test.model.log_loss },
    { name: "Distance only", log_loss: metrics.test.distance.log_loss },
    { name: "Constant rate", log_loss: metrics.test.constant.log_loss },
    { name: "StatsBomb xG", log_loss: metrics.statsbomb_xg.log_loss },
  ]
  return (
    <ChartContainer config={lossConfig} className="aspect-auto h-56 w-full">
      <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16, top: 8, bottom: 8 }}>
        <CartesianGrid horizontal={false} />
        <XAxis type="number" domain={[0, 0.4]} tickFormatter={(value) => Number(value).toFixed(2)} />
        <YAxis type="category" dataKey="name" width={110} tickLine={false} axisLine={false} />
        <ChartTooltip content={<ChartTooltipContent />} />
        <Bar dataKey="log_loss" fill="var(--color-log_loss)" radius={3} barSize={16} />
      </BarChart>
    </ChartContainer>
  )
}

export function CalibrationChart({ calibration }: { calibration: Analysis["shot_model"]["calibration"] }) {
  const series = {
    model: calibration.model.map((bin) => ({ mean_predicted: bin.mean_predicted, model: bin.fraction_positive })),
    distance: calibration.distance.map((bin) => ({
      mean_predicted: bin.mean_predicted,
      distance: bin.fraction_positive,
    })),
    constant: calibration.constant.map((bin) => ({
      mean_predicted: bin.mean_predicted,
      constant: bin.fraction_positive,
    })),
    statsbomb: calibration.statsbomb_xg.map((bin) => ({
      mean_predicted: bin.mean_predicted,
      statsbomb: bin.fraction_positive,
    })),
  }
  const values = [
    ...calibration.model,
    ...calibration.distance,
    ...calibration.constant,
    ...calibration.statsbomb_xg,
  ].flatMap((bin) => [bin.mean_predicted, bin.fraction_positive])
  const domainMax = Math.max(0.4, ...values, 0)
  const perfect = [
    { mean_predicted: 0, perfect: 0 },
    { mean_predicted: domainMax, perfect: domainMax },
  ]
  const config = {
    ...shotConfig,
    perfect: { label: "Perfect calibration", color: "#5c7264" },
  } satisfies ChartConfig

  return (
    <ChartContainer config={config} className="aspect-auto h-72 w-full">
      <ComposedChart margin={{ left: 8, right: 8, top: 8, bottom: 8 }}>
        <CartesianGrid />
        <XAxis
          dataKey="mean_predicted"
          type="number"
          domain={[0, domainMax]}
          tickFormatter={percentTick}
          label={{ value: "Predicted", position: "insideBottom", offset: -2, fill: "#c5d0c4" }}
        />
        <YAxis type="number" domain={[0, domainMax]} tickFormatter={percentTick} width={42} />
        <ChartTooltip content={<ChartTooltipContent />} />
        <ChartLegend content={<ChartLegendContent />} />
        <Line data={perfect} dataKey="perfect" stroke="var(--color-perfect)" strokeDasharray="4 4" dot={false} />
        <Line data={series.model} dataKey="model" stroke="var(--color-model)" dot={{ r: 3 }} strokeWidth={2} />
        <Line data={series.distance} dataKey="distance" stroke="var(--color-distance)" dot={{ r: 2 }} />
        <Scatter data={series.constant} dataKey="constant" fill="var(--color-constant)" />
        <Line
          data={series.statsbomb}
          dataKey="statsbomb"
          stroke="var(--color-statsbomb)"
          strokeDasharray="5 3"
          dot={{ r: 2 }}
        />
      </ComposedChart>
    </ChartContainer>
  )
}

export function DistanceCurve({ points }: { points: Analysis["shot_model"]["curves"]["straight"] }) {
  return (
    <ChartContainer config={curveConfig} className="aspect-auto h-64 w-full">
      <ComposedChart data={points} margin={{ left: 8, right: 8, top: 8, bottom: 8 }}>
        <CartesianGrid />
        <XAxis dataKey="distance" type="number" unit=" yd" />
        <YAxis tickFormatter={percentTick} width={42} />
        <ChartTooltip content={<ChartTooltipContent />} />
        <ChartLegend content={<ChartLegendContent />} />
        <Line dataKey="foot" stroke="var(--color-foot)" dot={false} strokeWidth={2} />
        <Line dataKey="head" stroke="var(--color-head)" dot={false} strokeWidth={2} />
      </ComposedChart>
    </ChartContainer>
  )
}

export function AngleCurve({ points }: { points: Analysis["shot_model"]["curves"]["fixed_distance"] }) {
  return (
    <ChartContainer config={curveConfig} className="aspect-auto h-64 w-full">
      <ComposedChart data={points} margin={{ left: 8, right: 8, top: 8, bottom: 8 }}>
        <CartesianGrid />
        <XAxis dataKey="angle_deg" type="number" domain={["dataMin", "dataMax"]} unit="°" />
        <YAxis tickFormatter={percentTick} width={42} />
        <ChartTooltip content={<ChartTooltipContent />} />
        <ChartLegend content={<ChartLegendContent />} />
        <Line dataKey="foot" stroke="var(--color-foot)" dot={false} strokeWidth={2} />
        <Line dataKey="head" stroke="var(--color-head)" dot={false} strokeWidth={2} />
      </ComposedChart>
    </ChartContainer>
  )
}

export function ObservedDistance({ rows }: { rows: Analysis["eda"]["distance"] }) {
  return (
    <ChartContainer config={observedConfig} className="aspect-auto h-64 w-full">
      <BarChart data={rows} margin={{ left: 8, right: 8, top: 8, bottom: 8 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="bin" tickLine={false} axisLine={false} />
        <YAxis tickFormatter={percentTick} width={42} />
        <ChartTooltip content={<ChartTooltipContent />} />
        <Bar dataKey="conversion" fill="var(--color-conversion)" radius={3} />
      </BarChart>
    </ChartContainer>
  )
}
