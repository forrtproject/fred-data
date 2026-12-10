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

| Project (replication DOI) | Rows | Changes | What changes | Script |
|---|---:|---:|---|---|
| Reproducibility Project: Psychology (10.1126/science.aac4716) | 97 | 97 | The final report, linked inside the study's registration (96); FLORA-001876's report is in no registration, so its live file is linked. FLORA-001920 linked another study's registration. | [rpp_reports.py](rpp_reports.py) |
| Holzmeister et al. 2024 (10.1038/s41562-024-02062-9) | 26 | 26 | The post-replication report per study, linked as the live file: the project's 2021 registrations hold only the pre-data plans | [holzmeister_reports.py](holzmeister_reports.py) |
| Boyce et al. 2023 (10.1098/rsos.231240) | 140 | 74 | Wayback copies of 72 RPubs reports; found or corrected reports; registered copies. Not changed: 41 rows with no shared report and FLORA-001873, which links another replication's report (#182) | [boyce_reports.py](boyce_reports.py) |
| X-Phi Replicability Project (10.1007/s13164-018-0400-9) | 40 | 19 | The post-replication form or report instead of the project page | [xphi_reports.py](xphi_reports.py) |
| Camerer et al. 2016 (10.1126/science.aaf0918) | 18 | 18 | The EERP final report (Wayback copy of the offline project website, byte-identical to the copy in osf.io/bzm54, which has no registration) instead of the supplementary materials | [camerer2016_reports.py](camerer2016_reports.py) |
| O'Donnell et al. 2021, scarcity (10.1073/pnas.2103313118) | 17 | 16 | The per-study write-up; FLORA-002078 (Tully) has none | [scarcity_reports.py](scarcity_reports.py) |
| Many Labs 5 (10.1177/2515245920958687) | 9 + 8 | 17 | 2 rows get their own AMPPS paper as `doi_r`, keeping the Many Labs 5 DOI in `alt_identifier_r`; 7 rows duplicate a record under the individual paper and are excluded (pair scope); the 8 rows that cite an individual Many Labs 5 paper get the Many Labs 5 DOI in `alt_identifier_r` | [ml5_reports.py](ml5_reports.py) |
| Many Labs 1 (10.1027/1864-9335/a000178) | 8 + 11 | 11 | No per-effect reports, so the web supplement, linked as the registered copy: 8 COS rows, and 3 validated entries that also get `doi_r`. 8 further validated entries are duplicates (below) | [ml1_reports.py](ml1_reports.py) |
| SCORE (10.1038/s41586-025-10078-y) | 166 | 1 | One project path becomes its file; 4 reports were deleted from OSF | [score_reports.py](score_reports.py) |
| Murphy et al. 2025, sports science (10.1007/s40279-025-02201-w) | 25 | 25 | Each study's post-completion registration (Replication Recipe form). FLORA-000549's form is an unregistered file | [delegated_reports.py](delegated_reports.py), [sports_choices.csv](sports_choices.csv) |
| Motoki & Iseki 2022, sensory marketing (10.3389/fcomm.2022.1048896) | 10 | 0 | All ten studies ran in one survey and are reported only in the paper | [sensory_choices.csv](sensory_choices.csv) |

Many Labs 2 and 3 and the unfinished RP: Cancer Biology studies have no per-study
reports beyond their papers. Soto (2019) is out of scope (#65).

79 linked reports exist only in a live OSF project, because no registration holds them
(X-Phi 39, Holzmeister 26, scarcity 7, Boyce 5, RP:P 1, sports 1):
[osf_live_only.csv](osf_live_only.csv). The Wayback Machine is no remedy for these: it
stores an OSF download under a signed, expiring storage address, so the `osf.io`
address does not replay.

Their licences (column `licence`, the component's own or its top-level project's) decide
whether FORRT can copy them into a registration of its own: Holzmeister's 26 (osf.io/sk82q,
CC BY 4.0), RP:P's FLORA-001876 (CC0) and one X-Phi report (osf.io/78sqa, CC BY 4.0) can
be copied with attribution. [archive_open_reports.py](archive_open_reports.py) put unchanged
copies of these 28 into registration [osf.io/vqwe3](https://osf.io/vqwe3) (made without a
project, as OSF no longer creates projects), with ATTRIBUTION.csv naming each file's
source, authors and licence; [archive_changes.json](archive_changes.json) links each of
the 28 rows to its own file there. The other 51, in 21 projects, carry no licence. They
stay linked in their public projects, which OSF keeps readable at the same addresses
after it makes all projects read-only on 19 February 2027; only private projects are
due to be removed.

## Not changed here: needs a person

- **Many Labs 1 duplicates.** 8 validated entries (VAL-000639, -641, -642, -644, -645,
  -646, -647, -648) repeat a COS row of the same original with the same outcome
  ([ml1_report_links.csv](ml1_report_links.csv)). flora_admin.py cannot exclude a
  validated record, and excluding the COS pair would also remove the repaired VAL rows.
  They are taken out by rejecting each one in the website's resolution form, as a
  duplicate of the COS row named in the file.
- **Boyce et al. (2023) entries without a report.** 41 rows have no individual report,
  and FLORA-001873 links a different replication's report. Four Boyce rows duplicate
  an RP:P row. How to treat these is open in [#182](https://github.com/forrtproject/fred-data/issues/182).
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
