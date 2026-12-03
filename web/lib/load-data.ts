import fs from "fs"
import path from "path"

import type { Analysis, MatchRow } from "@/lib/types"

export type DashboardData = {
  analysis: Analysis
  matches: MatchRow[]
}

export function loadDashboard(): DashboardData | null {
  const dir = path.join(process.cwd(), "data")
  const analysisPath = path.join(dir, "analysis.json")
  const matchesPath = path.join(dir, "matches.json")
  if (!fs.existsSync(analysisPath) || !fs.existsSync(matchesPath)) return null
  try {
    const analysis = JSON.parse(fs.readFileSync(analysisPath, "utf8")) as Analysis
    const matches = JSON.parse(fs.readFileSync(matchesPath, "utf8")) as MatchRow[]
    if (!analysis || analysis.schema !== 1 || !analysis.finding?.sentence) return null
    if (!Array.isArray(matches)) return null
    return { analysis, matches }
  } catch {
    return null
  }
}
