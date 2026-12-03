"use client"

import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts"

import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { League } from "@/lib/types"

const chartConfig = {
  points: { label: "Points", color: "#f4f0e6" },
  xpts: { label: "xPTS", color: "#f0a202" },
} satisfies ChartConfig

function LeagueView({ league }: { league: League }) {
  return (
    <div className="space-y-4">
      <p className="max-w-3xl text-base leading-7 text-foreground">{league.callout}</p>
      <p className="max-w-3xl text-sm leading-6 text-muted-foreground">
        xPTS is 3 times the model probability of a win plus the probability of a draw, summed over the
        club&apos;s matches. The model was fit on these leagues, so this table is an in-sample description.
        The held-out test is the tournament log loss above.
      </p>
      <div className="overflow-x-auto">
        <ChartContainer config={chartConfig} className="aspect-auto h-[640px] w-full min-w-[520px]">
          <BarChart
            data={league.teams}
            layout="vertical"
            margin={{ left: 8, right: 16, top: 8, bottom: 8 }}
          >
            <CartesianGrid horizontal={false} />
            <XAxis type="number" />
            <YAxis
              type="category"
              dataKey="short"
              width={112}
              tickLine={false}
              axisLine={false}
            />
            <ChartTooltip content={<ChartTooltipContent />} />
            <ChartLegend content={<ChartLegendContent />} />
            <Bar dataKey="points" fill="var(--color-points)" radius={2} barSize={7} />
            <Bar dataKey="xpts" fill="var(--color-xpts)" radius={2} barSize={7} />
          </BarChart>
        </ChartContainer>
      </div>
      <Table containerClassName="max-h-[32rem]">
        <TableHeader>
          <TableRow>
            <TableHead className="sticky top-0 bg-card">Pos</TableHead>
            <TableHead className="sticky top-0 bg-card">Club</TableHead>
            <TableHead className="sticky top-0 bg-card text-right">Pts</TableHead>
            <TableHead className="sticky top-0 bg-card text-right">GD</TableHead>
            <TableHead className="sticky top-0 bg-card text-right">xG diff</TableHead>
            <TableHead className="sticky top-0 bg-card text-right">xPTS</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {league.teams.map((team) => (
            <TableRow key={team.team} className={team.highlight ? "bg-primary/10" : undefined}>
              <TableCell className="tabular-nums">{team.rank_points}</TableCell>
              <TableCell>
                {team.team}
                <span className="ml-2 text-xs text-muted-foreground">xG rank {team.rank_xg}</span>
              </TableCell>
              <TableCell className="text-right tabular-nums">{team.points}</TableCell>
              <TableCell className="text-right tabular-nums">
                {team.goal_diff > 0 ? `+${team.goal_diff}` : team.goal_diff}
              </TableCell>
              <TableCell className="text-right tabular-nums">
                {team.xg_diff > 0 ? `+${team.xg_diff.toFixed(1)}` : team.xg_diff.toFixed(1)}
              </TableCell>
              <TableCell className="text-right tabular-nums">{team.xpts.toFixed(1)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

export function LeaguePanel({ leagues }: { leagues: League[] }) {
  if (leagues.length === 0) {
    return (
      <p className="text-muted-foreground">
        No full 2015/16 league file was available, so there is no points table.
      </p>
    )
  }
  if (leagues.length === 1) return <LeagueView league={leagues[0]} />
  return (
    <Tabs defaultValue={leagues[0].key}>
      <TabsList className="mb-4 flex h-auto flex-wrap">
        {leagues.map((league) => (
          <TabsTrigger key={league.key} value={league.key}>
            {league.competition}
          </TabsTrigger>
        ))}
      </TabsList>
      {leagues.map((league) => (
        <TabsContent key={league.key} value={league.key}>
          <LeagueView league={league} />
        </TabsContent>
      ))}
    </Tabs>
  )
}
