export type Better = "xg" | "shots" | "tie" | "unclear"

export type Finding = {
  sentence: string
  xg_log_loss: number
  shot_log_loss: number
  gap: number
  se: number
  n: number
  better: Better
  baseline_log_loss: number
  beats_baseline: boolean
  baseline_note: string | null
  competitions: string[]
  by_competition: {
    competition: string
    n: number
    xg_log_loss: number
    shot_log_loss: number
    gap: number
  }[]
}

export type SeasonRow = {
  competition: string
  season: string
  role: string
  split: string
  matches: number
  teams: number
  expected_matches: number | null
  kept: boolean
  reason: string
}

export type MetricBlock = {
  log_loss: number
  brier: number
  n: number
  goals: number
}

export type CalibrationBin = {
  mean_predicted: number
  fraction_positive: number
  n: number
}

export type LeagueTeam = {
  team: string
  short: string
  played: number
  points: number
  goal_diff: number
  goals_for: number
  goals_against: number
  xg_for: number
  xg_against: number
  xg_diff: number
  shots_for: number
  shots_against: number
  xpts: number
  rank_points: number
  rank_xg: number
  highlight: boolean
}

export type League = {
  key: string
  competition: string
  season: string
  competition_id: number
  in_sample: boolean
  highlight_team: string | null
  callout: string
  teams: LeagueTeam[]
}

export type Story = {
  match_id: number
  date: string
  competition: string
  season: string
  label: string
  stage: string | null
  home: string
  away: string
  home_score: number
  away_score: number
  home_xg: number
  away_xg: number
  home_shots: number
  away_shots: number
  result: string
  kicker: string
  note: string
}

export type MatchRow = {
  match_id: number
  date: string
  competition: string
  season: string
  label: string
  stage: string | null
  home: string
  away: string
  home_score: number
  away_score: number
  home_xg: number
  away_xg: number
  home_shots: number
  away_shots: number
  result: string
  split: string
  story: boolean
}

export type CurvePoint = {
  distance: number
  angle_deg: number
  foot: number
  head: number
  y?: number
}

export type Analysis = {
  schema: number
  question: string
  attribution: { source: string; url: string; note: string }
  finding: Finding
  seasons: SeasonRow[]
  shot_model: {
    family: string
    regularization: string
    dropped_features: string[]
    features: {
      name: string
      label: string
      coefficient: number
      odds_ratio: number
      dropped: boolean
    }[]
    intercept: number
    penalty: { goals: number; n: number; rate: number }
    other: { goals: number; n: number; rate: number }
    metrics: {
      train: { model: MetricBlock; distance: MetricBlock; constant: MetricBlock }
      test: { model: MetricBlock; distance: MetricBlock; constant: MetricBlock }
      statsbomb_xg: MetricBlock
      model_on_statsbomb_rows: MetricBlock
    }
    calibration: {
      model: CalibrationBin[]
      distance: CalibrationBin[]
      constant: CalibrationBin[]
      statsbomb_xg: CalibrationBin[]
    }
    reference_sentence: string
    heatmap: {
      x0: number
      y0: number
      cell: number
      ncols: number
      nrows: number
      values: number[][]
      description: string
    }
    curves: { straight: CurvePoint[]; fixed_distance: CurvePoint[] }
    scenarios: { id: string; label: string; xg: number; distance: number; angle_deg: number }[]
    readings: string[]
  }
  match_model: {
    test: {
      xg_log_loss: number
      shot_log_loss: number
      baseline_log_loss: number
      gap: number
      se: number
      n: number
    }
    train: {
      xg_log_loss: number
      shot_log_loss: number
      baseline_log_loss: number
      n: number
    }
    by_competition: Finding["by_competition"]
    baseline_rates: { home_win: number; draw: number; away_win: number }
  }
  leagues: League[]
  stories: Story[]
  eda: {
    distance: { bin: string; shots: number; goals: number; conversion: number }[]
    body_part: { body_part: string; shots: number; goals: number; conversion: number }[]
    situation: { situation: string; shots: number; goals: number; conversion: number }[]
  }
  method: {
    shot_definition: string
    features_note: string
    left_out: string[]
    baseline_rates: { home_win: number; draw: number; away_win: number }
    own_goal_events: number
    name_note: string | null
    train_matches: number
    test_matches: number
    train_shots: number
    test_shots: number
  }
}
