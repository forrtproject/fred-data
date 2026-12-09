# Individual reports for many-study replications (issue #65)

A FLoRA row whose replication comes from a many-study paper should link that study's own
final report in `url_r`. It should never link the meta-paper, a dataset (such as
osf.io/4ewkh) or a project page. The build appends "Individual report available at
<url_r>" to these rows' references (`META_PAPER_DOIS` in flora-validation's
`transform_sources.py`).

FLoRA is built in [flora-validation](https://github.com/forrtproject/flora-validation);
`output/flora.csv` here is a copy. Corrections go through its FLoRA tab. Here they are
prepared as one `scripts/flora_admin.py batch` file, which a person with an admin
sign-in dry-runs and then applies (see flora-validation's `AGENTS.md`).

**The change file:** [flora_changes.json](flora_changes.json) (the same changes as a
table: [flora_changes.csv](flora_changes.csv)). flora_admin.py takes at most 200
changes per batch, so the file is also split into `flora_changes.part1.json`,
`flora_changes.part2.json` and so on.

## Rules

- **Durable copies only.** Only registrations are kept on OSF for good. A report that
  sits in a live OSF project is therefore linked as its copy inside a registration of
  that project: the identical file (same SHA-256), from the newest registration that
  holds it. A report that no registration holds keeps its live link and is listed in
  [osf_live_only.csv](osf_live_only.csv). Reports on RPubs are linked as Wayback
  Machine captures of the report file, made with [archive_rpubs.py](archive_rpubs.py)
  ([rpubs_wayback.csv](rpubs_wayback.csv)). The Camerer et al. (2016) reports are on
  an offline website and are linked as Internet Archive copies.
- **A report, not a plan.** Pre-data reports, proposals, materials and the original
  authors' comments are never linked. Where a choice needed reading, the reviewed choice
  and its evidence are stored next to the script (for example
  [rpp_decisions.csv](rpp_decisions.csv)) and applied on every run.
- **Flag, don't guess.** A row is left unchanged and listed when no report exists, or
  when the evidence does not settle which file is the report.

## Projects

COUNTS_TABLE

## Not changed here: needs a person

- **Many Labs 1 duplicates.** 8 validated entries (VAL-000639, -641, -642, -644, -645,
  -646, -647, -648) repeat a COS row of the same original with the same outcome
  ([ml1_report_links.csv](ml1_report_links.csv)). flora_admin.py cannot exclude a
  validated record, and excluding the COS pair would also remove the repaired VAL rows.
  They are taken out by rejecting each one in the website's resolution form, as a
  duplicate of the COS row named in the file.
- **Boyce et al. (2023) entries without a report.** 41 rows have no individual report,
  and FLORA-001873 links a different replication's report. Four Boyce rows duplicate
  an RP:P row. How to treat these is open in BOYCE_ISSUE.
- **SCORE.** Four reports were deleted from OSF (HTTP 410: FLORA-002867, -002886,
  -002893, -002906); see [score_report_links.csv](score_report_links.csv).

## Rerun

From the repository root:

```
python3 -I validation/many-study-reports/archive_rpubs.py   # only when Boyce's RPubs links change
python3 -I validation/many-study-reports/build_changes.py
```

`build_changes.py` runs every project's script, merges their changes, relinks reports
in live OSF projects to their registered copies, and checks that each record is changed
at most once, each note fits flora_admin.py's 3 to 500 characters, and each new link
answers. OSF and web answers are cached in `cache/` here (gitignored); a project
script's `--refresh` fetches them again. Once the corrections are applied and
flora.csv is synced, a rerun shows the rows as unchanged.

## Applying

The edits need an admin sign-in for the validation website: `FLORA_ADMIN_HANDLE` and
`FLORA_ADMIN_PASSWORD` in `/home/lukas/flora-validation/.env` (gitignored). The script
is on flora-validation's `main`. From the fred-data root, run a dry run first:

```
git -C /home/lukas/flora-validation fetch -q origin
git -C /home/lukas/flora-validation show origin/main:scripts/flora_admin.py > /tmp/flora_admin.py
python3 /tmp/flora_admin.py --env /home/lukas/flora-validation/.env batch validation/many-study-reports/flora_changes.part1.json
```

Then rerun the last line with `--apply --plan CODE`, using the code the dry run prints,
and repeat for each part. The website refuses changes between 02:00 and 05:00 UTC.
