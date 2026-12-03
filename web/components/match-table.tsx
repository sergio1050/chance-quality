"use client"

import { useMemo, useState } from "react"

import { Badge } from "@/components/ui/badge"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { formatDate } from "@/lib/format"
import type { MatchRow } from "@/lib/types"

const splitLabel: Record<string, string> = {
  train: "Train",
  test: "Test",
  optional: "Table",
}

export function MatchTable({ matches }: { matches: MatchRow[] }) {
  const options = useMemo(() => {
    const seen: string[] = []
    for (const match of matches) {
      if (!seen.includes(match.label)) seen.push(match.label)
    }
    return seen
  }, [matches])
  const [competition, setCompetition] = useState("all")
  const rows = competition === "all" ? matches : matches.filter((match) => match.label === competition)

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Select value={competition} onValueChange={setCompetition}>
          <SelectTrigger className="w-full sm:w-80" aria-label="Competition">
            <SelectValue placeholder="Competition" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All competitions</SelectItem>
            {options.map((label) => (
              <SelectItem key={label} value={label}>
                {label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <p className="text-sm text-muted-foreground">{rows.length} matches</p>
      </div>
      {rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">No matches in this competition.</p>
      ) : (
        <Table containerClassName="max-h-[32rem]">
          <TableHeader>
            <TableRow>
              <TableHead className="sticky top-0 z-10 bg-card">Date</TableHead>
              <TableHead className="sticky top-0 z-10 bg-card">Match</TableHead>
              <TableHead className="sticky top-0 z-10 bg-card text-right">xG</TableHead>
              <TableHead className="sticky top-0 z-10 bg-card text-right">Shots</TableHead>
              <TableHead className="sticky top-0 z-10 bg-card">Set</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((match) => (
              <TableRow key={match.match_id} className={match.story ? "bg-primary/10" : undefined}>
                <TableCell className="whitespace-nowrap text-muted-foreground">
                  {formatDate(match.date)}
                </TableCell>
                <TableCell className="min-w-56">
                  <span className="block text-xs text-muted-foreground">{match.label}</span>
                  <span className="tabular-nums">
                    {match.home} {match.home_score}–{match.away_score} {match.away}
                  </span>
                  {match.story ? (
                    <Badge variant="outline" className="ml-2 align-middle">
                      Score ≠ xG
                    </Badge>
                  ) : null}
                </TableCell>
                <TableCell className="whitespace-nowrap text-right tabular-nums">
                  {match.home_xg.toFixed(2)}–{match.away_xg.toFixed(2)}
                </TableCell>
                <TableCell className="whitespace-nowrap text-right tabular-nums">
                  {match.home_shots}–{match.away_shots}
                </TableCell>
                <TableCell>
                  <Badge variant={match.split === "test" ? "default" : "secondary"}>
                    {splitLabel[match.split] ?? match.split}
                  </Badge>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  )
}
