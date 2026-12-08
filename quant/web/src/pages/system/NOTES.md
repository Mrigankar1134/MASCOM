# System page: notes for QA (Package F)

## Promote to shared
- **`fmtIn(minutes)`** ("in 3 h 55 min") and **`hhmm(minutes)`** in `lib.ts`: duration and clock formatting that
  `@/lib/dates` does not have. They are the only formatting outside `@/lib` on this page.
- **Freshness thresholds**: the page uses `freshnessOf` from `@/components/domain` (30 h and 78 h, the same as the
  top-bar chip) so the two can never disagree. The brief asked for a warning at about 36 hours; if that is the number
  wanted, change `FRESH_HOURS` in `src/data/constants.ts` and both follow. "Over a day old" is drawn as a warning
  here (warn badge and banner), not neutral as in plan 6.8.
- **Schedule timeline** (`components/ScheduleTimeline.tsx`) is page-local as planned; it switches layout with
  container queries (`@container`, `@xl`, `@4xl`, `@5xl`), which no shared component uses yet.

## Things the data does not say (hard-coded here, with the source)
- **Which files are daily** (`FILES` in `lib.ts`): the evening job runs `web-export --daily`
  (`deploy/aws/run.sh`), so performance.json and research.json are rebuilt only when the research is re-run
  (`DAILY` / `STATIC` in `quantmodel/webexport.py`). They show "On demand" and never raise a stale warning;
  with the plan's age rule they would look stale on the server for ever. A `cadence` field in meta.json would
  remove the constant.
- **Which jobs run every day** (`EVERY_DAY_JOBS`: web, backup) comes from `deploy/aws/quantmodel.cron`; the rest are
  Monday to Friday. Used for the "next job" line and to fade resting jobs at the weekend. A `days` field per job
  in `meta.schedule` would remove it.
- **Pipeline copy and the job → stage map** (`components/Pipeline.tsx`) are static, from `quant/README.md`,
  `docs/ROBUSTNESS.md` and the cron comments. Jobs not in the map appear under "Also every night".

## Deviations from PLAN.md 6.8 (all deliberate)
- **Order**: data status banner, data files, schedule, pipeline, then horizons beside about. The plan put the
  schedule first; the brief leads with freshness.
- **Data status banner** (new): one word for all seven files, the last build and the next rebuild.
- **"How it flows"** (new, asked for in the brief): sources → models → sheet → site, then a person.
- **Data files caption**: the plan's "weekends and holidays look old" is not true of `generated_at` (the web job runs
  every day); what stands still on those days is the market date under "As of". The caption says that.
- **"As of" column** adds what the date means (Sheet date, Closes scored, Backtest ends, Last tracked day,
  Newest filing); the tables are not sortable.
- **Timeline**: the time has its own column; the "now" marker is a line with a labelled pill under the last row.
  Outside 08:00–24:00 IST there is no line, and the status strip above the axis carries the time and the next job.
