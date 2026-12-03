import { Button } from "@/components/ui/button"

export function EmptyState() {
  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col justify-center px-4 py-16">
      <p className="text-sm uppercase tracking-[0.18em] text-primary">Chance quality</p>
      <h1 className="mt-3 font-serif text-4xl leading-tight text-foreground">
        The analysis export is not in this build yet.
      </h1>
      <p className="mt-4 text-base leading-7 text-muted-foreground">
        From the project directory, install the Python dependencies and run the pipeline. Then start
        the dashboard again.
      </p>
      <pre className="mt-6 overflow-x-auto rounded-md border bg-card p-4 text-sm text-foreground">
        uv sync{"\n"}
        uv run python -m pipeline
      </pre>
      <div className="mt-6">
        <Button variant="outline" asChild>
          <a href="https://github.com/statsbomb/open-data">StatsBomb open data</a>
        </Button>
      </div>
      <p className="mt-8 text-sm leading-6 text-muted-foreground">
        Shot events and scores come from StatsBomb open data. This page publishes the analysis, not
        the event data.{" "}
        <a className="text-primary underline-offset-4 hover:underline" href="https://github.com/statsbomb/open-data">
          github.com/statsbomb/open-data
        </a>
      </p>
    </main>
  )
}
