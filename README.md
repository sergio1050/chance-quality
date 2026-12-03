# Chance quality

After you account for where a shot is taken, does chance quality (expected goals) predict who wins better than counting shots?

This project fits a small expected-goals model on public [StatsBomb open data](https://github.com/statsbomb/open-data) and compares it with raw shot counts. The 2015/16 Premier League and Serie A train the model. The 2022 World Cup and Euro 2024 are held out. The dashboard states the measured result. It does not ship the event data.

## Live Demo

**[Open Chance Quality Dashboard](https://chance-quality-phi.vercel.app/)**

Explore the interactive dashboard comparing expected goals
and shot volume as predictors of football match outcomes.

## Measured result

On 115 held-out matches (FIFA World Cup 2022 and UEFA Euro 2024), xG difference and shot difference were not clearly separated: multinomial log loss **1.051** for xG difference and **1.044** for shot difference (gap **−0.007**, standard error **0.033**). The two tournaments do not agree. Shot difference was lower at the World Cup (gap −0.026 on 64 matches) and xG difference was lower at Euro 2024 (gap +0.018 on 51 matches). Both beat a constant prediction of the training result rates (log loss 1.083).

On the 760 training matches the same comparison did favour xG (0.985 versus 1.051). Those matches were used to fit the model, so that gap is not the test.

The shot model itself is sharper than ignoring where the shot was taken. On 2,728 tournament shots its log loss is 0.262, against 0.278 for distance only and 0.306 for one conversion rate. StatsBomb's own xG, used only as a reference, scores 0.247 on the same shots.

The 2015/16 Premier League file is the full 380-match season. Leicester City finished 1st with 81 points and an xG difference of +17.6 (4th on xG difference). The xG-difference model assigned them 60.6 expected points.

Ligue 1 2015/16 has 377 matches in the open data, not 380, and the Bundesliga file has 34 matches, not 306, so neither was used for training. The Indian Super League 2021/22 (115 matches) is only a filter on the match table.

## Reproduce

Python 3.12, [uv](https://docs.astral.sh/uv/), and Node.js.

```bash
uv sync
uv run python -m pipeline
cd web
npm install
npm run dev
```

The dashboard listens on port 4317. The first pipeline run downloads the allowlisted competitions. Raw JSON is stored locally and is not part of the repository.

```bash
uv run pytest
```

## Data

StatsBomb (Hudl) publishes this event data for research and football analytics. Their [user agreement](https://github.com/statsbomb/open-data) asks for a credit on published analysis and does not allow resale of the data. This repository publishes the model, the metrics, and the match-level totals.

## Method, in short

- Shot geometry uses the StatsBomb 120 by 80 pitch. Distance is yards to the goal centre `(120, 40)`. The angle is the angle between the posts at `(120, 36)` and `(120, 44)`. The penalty spot `(108, 40)` is the geometry check: 12 yards.
- A logistic regression scores open-play shots and direct free kicks from distance, angle, body part, first time, under pressure, and a small technique group.
- Penalties are held out of that regression and given the training-set conversion rate (167 of 212, 78.8%). Own goals are excluded.
- StatsBomb's own xG is a reference line, never a feature.
- The headline is multinomial log loss for home win, draw, and away win, using xG difference versus shot difference, on the held-out tournaments.
