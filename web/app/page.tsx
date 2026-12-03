import type { Metadata } from "next"

import { AngleCurve, CalibrationChart, DistanceCurve, MatchLossChart, ObservedDistance, ShotLossChart } from "@/components/charts"
import { EmptyState } from "@/components/empty-state"
import { LeaguePanel } from "@/components/league-panel"
import { MatchTable } from "@/components/match-table"
import { PitchMap } from "@/components/pitch-map"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatLoss, formatPercent, formatSigned } from "@/lib/format"
import { loadDashboard } from "@/lib/load-data"
import type { Analysis, Better } from "@/lib/types"

export function generateMetadata(): Metadata {
  const data = loadDashboard()
  return {
    title: "Chance quality",
    description:
      data?.analysis.finding.sentence ??
      "Does expected goals predict match winners better than counting shots, once location is taken into account?",
  }
}

const gapCaption: Record<Better, string> = {
  xg: "xG had the lower log loss.",
  shots: "Shot volume had the lower log loss.",
  tie: "The rounded log losses match.",
  unclear: "The gap is inside the noise of this test.",
}

function bodyRate(analysis: Analysis, name: string): string | null {
  const row = analysis.eda.body_part.find((item) => item.body_part === name)
  if (!row) return null
  return `${formatPercent(row.conversion)} (${row.goals} of ${row.shots.toLocaleString()})`
}

export default function Page() {
  const data = loadDashboard()
  if (!data) return <EmptyState />
  const { analysis, matches } = data
  const finding = analysis.finding
  const shot = analysis.shot_model
  const train = analysis.match_model.train
  const rates = analysis.match_model.baseline_rates
  const foot = bodyRate(analysis, "foot")
  const head = bodyRate(analysis, "head")
  const trainFavoursXg = train.xg_log_loss < train.shot_log_loss
  const testShot = shot.metrics.test

  return (
    <div>
      <header className="border-b border-border">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-4">
          <div className="flex items-center gap-3">
            <span className="inline-block h-3 w-3 bg-primary" aria-hidden />
            <span className="text-sm uppercase tracking-[0.18em]">Chance quality</span>
          </div>
          <Button variant="outline" asChild>
            <a href="#method">Method</a>
          </Button>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4">
        <section id="answer" className="py-10">
          <p className="text-sm uppercase tracking-[0.16em] text-primary">
            {finding.competitions.join(" · ")}
          </p>
          <h1 className="mt-3 max-w-4xl font-serif text-3xl leading-tight text-foreground sm:text-5xl">
            {finding.sentence}
          </h1>
          <p className="mt-4 max-w-3xl text-base leading-7 text-muted-foreground">
            {analysis.question} Lower log loss is better. The gap is shot-difference log loss minus
            xG-difference log loss, so a positive gap would mean xG predicted the result better.
          </p>
          <div className="mt-8 grid gap-3 sm:grid-cols-3">
            <Card>
              <CardHeader className="p-4 pb-2">
                <CardDescription>xG difference</CardDescription>
                <CardTitle className="font-serif text-4xl tabular-nums">{formatLoss(finding.xg_log_loss)}</CardTitle>
              </CardHeader>
              <CardContent className="p-4 pt-0 text-sm text-muted-foreground">Multinomial log loss</CardContent>
            </Card>
            <Card>
              <CardHeader className="p-4 pb-2">
                <CardDescription>Shot difference</CardDescription>
                <CardTitle className="font-serif text-4xl tabular-nums">{formatLoss(finding.shot_log_loss)}</CardTitle>
              </CardHeader>
              <CardContent className="p-4 pt-0 text-sm text-muted-foreground">Multinomial log loss</CardContent>
            </Card>
            <Card>
              <CardHeader className="p-4 pb-2">
                <CardDescription>Gap</CardDescription>
                <CardTitle className="font-serif text-4xl tabular-nums text-primary">
                  {formatSigned(finding.gap)}
                </CardTitle>
              </CardHeader>
              <CardContent className="p-4 pt-0 text-sm text-muted-foreground">
                {gapCaption[finding.better]} SE {formatLoss(finding.se)}.
              </CardContent>
            </Card>
          </div>
          <div className="mt-6 grid gap-6 lg:grid-cols-[1.1fr_0.9fr] lg:items-center">
            <MatchLossChart
              xg={finding.xg_log_loss}
              shots={finding.shot_log_loss}
              baseline={finding.baseline_log_loss}
            />
            <div className="space-y-3 text-sm leading-6 text-muted-foreground">
              {finding.beats_baseline ? (
                <p>
                  Both differences beat a constant prediction of the training result rates (log loss{" "}
                  {formatLoss(finding.baseline_log_loss)}: {formatPercent(rates.home_win)} home,{" "}
                  {formatPercent(rates.draw)} draw, {formatPercent(rates.away_win)} away).
                </p>
              ) : (
                <p>{finding.baseline_note}</p>
              )}
              <p>
                {trainFavoursXg
                  ? `On the ${train.n} training matches, xG difference did have the lower log loss (${formatLoss(train.xg_log_loss)} versus ${formatLoss(train.shot_log_loss)}).`
                  : `On the ${train.n} training matches, shot difference had log loss ${formatLoss(train.shot_log_loss)} and xG difference ${formatLoss(train.xg_log_loss)}.`}{" "}
                Those matches were used to fit the model. The tournament number is the test.
              </p>
            </div>
          </div>
          <div className="mt-6 overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Competition</TableHead>
                  <TableHead className="text-right">Matches</TableHead>
                  <TableHead className="text-right">xG log loss</TableHead>
                  <TableHead className="text-right">Shot log loss</TableHead>
                  <TableHead className="text-right">Gap</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {finding.by_competition.map((row) => (
                  <TableRow key={row.competition}>
                    <TableCell>{row.competition}</TableCell>
                    <TableCell className="text-right tabular-nums">{row.n}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatLoss(row.xg_log_loss)}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatLoss(row.shot_log_loss)}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatSigned(row.gap)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </section>

        <section id="league" className="border-t border-border py-10">
          <p className="text-sm uppercase tracking-[0.16em] text-primary">2015/16 leagues</p>
          <h2 className="mt-2 font-serif text-3xl">Points against xG</h2>
          <div className="mt-6">
            <LeaguePanel leagues={analysis.leagues} />
          </div>
        </section>

        <section id="pitch" className="border-t border-border py-10">
          <p className="text-sm uppercase tracking-[0.16em] text-primary">The shot model</p>
          <h2 className="mt-2 font-serif text-3xl">Where a shot becomes a chance</h2>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-muted-foreground">{shot.heatmap.description}</p>
          <div className="mt-6 grid gap-6 lg:grid-cols-[1.15fr_0.85fr]">
            <PitchMap heatmap={shot.heatmap} />
            <div className="space-y-4">
              {shot.readings.map((sentence) => (
                <p key={sentence} className="text-base leading-7">
                  {sentence}
                </p>
              ))}
              {foot && head ? (
                <p className="text-sm leading-6 text-muted-foreground">
                  In the training leagues, ignoring location, headers were scored at {head} and foot shots at{" "}
                  {foot}. The model comparison above holds the spot fixed.
                </p>
              ) : null}
            </div>
          </div>
          <div className="mt-8 overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Same profile, one change</TableHead>
                  <TableHead className="text-right">Distance</TableHead>
                  <TableHead className="text-right">Angle</TableHead>
                  <TableHead className="text-right">Model xG</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {shot.scenarios.map((scenario) => (
                  <TableRow key={scenario.id}>
                    <TableCell>{scenario.label}</TableCell>
                    <TableCell className="text-right tabular-nums">{scenario.distance.toFixed(0)} yd</TableCell>
                    <TableCell className="text-right tabular-nums">{scenario.angle_deg.toFixed(1)}°</TableCell>
                    <TableCell className="text-right tabular-nums">{formatPercent(scenario.xg)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <div className="mt-8 grid gap-6 lg:grid-cols-3">
            <div>
              <h3 className="mb-2 text-sm uppercase tracking-[0.14em] text-muted-foreground">
                Observed conversion
              </h3>
              <ObservedDistance rows={analysis.eda.distance} />
            </div>
            <div>
              <h3 className="mb-2 text-sm uppercase tracking-[0.14em] text-muted-foreground">
                Model, straight at goal
              </h3>
              <DistanceCurve points={shot.curves.straight} />
            </div>
            <div>
              <h3 className="mb-2 text-sm uppercase tracking-[0.14em] text-muted-foreground">
                Model, 18 yards out
              </h3>
              <AngleCurve points={shot.curves.fixed_distance} />
            </div>
          </div>
          <p className="mt-3 text-sm text-muted-foreground">
            Observed conversion is training-league shots other than penalties, binned by distance to the goal
            centre. The model curves hold technique at normal, not first time, and not under pressure. The
            right-hand chart keeps the shot 18 yards from the centre of the goal and moves it toward the
            touchline.
          </p>
        </section>

        <section id="calibration" className="border-t border-border py-10">
          <p className="text-sm uppercase tracking-[0.16em] text-primary">Held-out shots</p>
          <h2 className="mt-2 font-serif text-3xl">Calibration, then the matches that split</h2>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-muted-foreground">
            On {testShot.model.n.toLocaleString()} tournament shots the logistic model has log loss{" "}
            {formatLoss(testShot.model.log_loss)} and Brier score {formatLoss(testShot.model.brier)}. A
            distance-only model is {formatLoss(testShot.distance.log_loss)}. A single conversion rate is{" "}
            {formatLoss(testShot.constant.log_loss)}.
          </p>
          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <CalibrationChart calibration={shot.calibration} />
            <div>
              <ShotLossChart metrics={shot.metrics} />
              <p className="mt-3 text-sm leading-6 text-muted-foreground">{shot.reference_sentence}</p>
            </div>
          </div>
          <div className="mt-8 grid gap-4 md:grid-cols-3">
            {analysis.stories.map((story) => (
              <Card key={story.match_id}>
                <CardHeader>
                  <CardDescription className="text-primary">{story.kicker}</CardDescription>
                  <CardTitle className="font-serif text-2xl leading-snug">
                    {story.home} {story.home_score}–{story.away_score} {story.away}
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-3 text-sm leading-6">
                  <p>{story.note}</p>
                  <p className="text-muted-foreground">
                    {story.label}
                    {story.stage ? ` · ${story.stage}` : ""}
                  </p>
                  <div className="flex gap-2">
                    <Badge variant="secondary">xG {story.home_xg.toFixed(2)}–{story.away_xg.toFixed(2)}</Badge>
                    <Badge variant="outline">Shots {story.home_shots}–{story.away_shots}</Badge>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>

        <section id="matches" className="border-t border-border py-10">
          <p className="text-sm uppercase tracking-[0.16em] text-primary">Every match</p>
          <h2 className="mt-2 font-serif text-3xl">Match table</h2>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-muted-foreground">
            Train rows are the leagues used to fit the model. Test rows are the tournaments in the headline.
            The Indian Super League is a filter only. Rows marked Score ≠ xG are the three matches above.
          </p>
          <div className="mt-6">
            <MatchTable matches={matches} />
          </div>
        </section>

        <section id="method" className="border-t border-border py-10">
          <p className="text-sm uppercase tracking-[0.16em] text-primary">Method</p>
          <h2 className="mt-2 font-serif text-3xl">What went into the number</h2>
          <div className="mt-6 max-w-3xl space-y-4 text-base leading-7">
            <p>{analysis.question}</p>
            <p>{analysis.method.shot_definition}</p>
            <p>{analysis.method.features_note}</p>
            <p>
              {shot.regularization === "none"
                ? "The fit is an unpenalized logistic regression."
                : "The unpenalized fit did not converge, so the reported model uses mild L2 regularization."}{" "}
              {shot.dropped_features.length === 0
                ? "Every feature varied in the training shots."
                : `Dropped for lack of variation: ${shot.dropped_features.join(", ")}.`}{" "}
              The intercept is {formatLoss(shot.intercept)}. Coefficients are joint log-odds: distance is per
              yard and angle is per radian, each holding the other features fixed. Walking toward goal changes
              distance and angle together, which is what the curves show.
            </p>
          </div>
          <h3 className="mt-8 text-sm uppercase tracking-[0.14em] text-muted-foreground">Seasons</h3>
          <ul className="mt-3 max-w-3xl space-y-2 text-sm leading-6">
            {analysis.seasons.map((season) => (
              <li key={`${season.competition}-${season.season}`}>
                <span className="text-foreground">{season.competition} {season.season}.</span>{" "}
                <span className="text-muted-foreground">{season.reason}</span>
              </li>
            ))}
          </ul>
          {analysis.method.name_note ? (
            <p className="mt-4 max-w-3xl text-sm leading-6 text-muted-foreground">{analysis.method.name_note}</p>
          ) : null}
          <h3 className="mt-8 text-sm uppercase tracking-[0.14em] text-muted-foreground">Shot-level scores</h3>
          <div className="mt-3 overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Model</TableHead>
                  <TableHead className="text-right">Train log loss</TableHead>
                  <TableHead className="text-right">Test log loss</TableHead>
                  <TableHead className="text-right">Test Brier</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                <TableRow>
                  <TableCell>This model</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.train.model.log_loss)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.test.model.log_loss)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.test.model.brier)}</TableCell>
                </TableRow>
                <TableRow>
                  <TableCell>Distance only</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.train.distance.log_loss)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.test.distance.log_loss)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.test.distance.brier)}</TableCell>
                </TableRow>
                <TableRow>
                  <TableCell>Constant rate</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.train.constant.log_loss)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.test.constant.log_loss)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.test.constant.brier)}</TableCell>
                </TableRow>
                <TableRow>
                  <TableCell>StatsBomb xG, reference</TableCell>
                  <TableCell className="text-right text-muted-foreground">—</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.statsbomb_xg.log_loss)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatLoss(shot.metrics.statsbomb_xg.brier)}</TableCell>
                </TableRow>
              </TableBody>
            </Table>
          </div>
          <p className="mt-2 text-sm text-muted-foreground">
            Training shots in the design matrix: {analysis.method.train_shots.toLocaleString()}. Test shots:{" "}
            {analysis.method.test_shots.toLocaleString()}.
          </p>
          <h3 className="mt-8 text-sm uppercase tracking-[0.14em] text-muted-foreground">Coefficients</h3>
          <div className="mt-3 overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Feature</TableHead>
                  <TableHead className="text-right">Log-odds</TableHead>
                  <TableHead className="text-right">Odds ratio</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {shot.features.map((feature) => (
                  <TableRow key={feature.name}>
                    <TableCell>{feature.label}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatSigned(feature.coefficient)}</TableCell>
                    <TableCell className="text-right tabular-nums">{feature.odds_ratio.toFixed(3)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <h3 className="mt-8 text-sm uppercase tracking-[0.14em] text-muted-foreground">Left out</h3>
          <ul className="mt-3 max-w-3xl list-disc space-y-2 pl-5 text-sm leading-6 text-muted-foreground">
            {analysis.method.left_out.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto max-w-6xl space-y-3 px-4 py-8 text-sm leading-6 text-muted-foreground">
          <p>
            {analysis.attribution.note} Shot events and scores come from{" "}
            <a className="text-primary underline-offset-4 hover:underline" href={analysis.attribution.url}>
              {analysis.attribution.source}
            </a>
            . Their user agreement asks for that credit and does not allow resale of the data.
          </p>
          <Button variant="link" className="h-auto px-0" asChild>
            <a href="#answer">Back to the result</a>
          </Button>
        </div>
      </footer>
    </div>
  )
}
