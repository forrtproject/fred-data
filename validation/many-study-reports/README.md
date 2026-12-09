# Individual reports for many-study replications (issue #65)

A FLoRA row whose replication is a many-study paper should link, in `url_r`, that
study's own final report: never the meta-paper, a dataset (such as osf.io/4ewkh) or a
project page. The build appends "Individual report available at <url_r>" to these rows'
references (`META_PAPER_DOIS` in flora-validation's `transform_sources.py`).

FLoRA is built in [flora-validation](https://github.com/forrtproject/flora-validation);
`output/flora.csv` here is a copy. Corrections go through its FLoRA tab, here as
`scripts/flora_admin.py batch` files, which a person with an admin sign-in dry-runs and
then applies (flora-validation `AGENTS.md`).

## Status

| Project | Rows | Proposed | Files |
|---|---:|---|---|
| Reproducibility Project: Psychology, doi:10.1126/science.aac4716 | 97 | 89 changes, 8 already correct | [rpp_report_links.csv](rpp_report_links.csv), [rpp_url_r_batch.json](rpp_url_r_batch.json) |
| Holzmeister et al. 2024, doi:10.1038/s41562-024-02062-9 | 26 | 26 changes | [holzmeister_report_links.csv](holzmeister_report_links.csv), [holzmeister_url_r_batch.json](holzmeister_url_r_batch.json) |

Every proposed link is an OSF file page, `https://osf.io/<file id>`, checked to resolve
to a file through the OSF API.

**RP:P.** Most rows linked the DOI of the study project's OSF *registration*; eight
already linked the report file. [rpp_reports.py](rpp_reports.py) finds each study's live
project twice, from the row's own link (registration → project it was registered from;
file → its project) and from the master data file (osf.io/fgjvw) by journal, volume and
first page, and flags any disagreement. It then picks the report with the rules of
flora-wikipedia's `osc_rpp.pick_report`: pre-data reports, proposals, materials and the
original authors' comments are skipped; files named final/report win; then the latest,
a PDF before its Word copy. Its picks agree with all 23 reports flora-wikipedia had
already chosen and read.

The script flagged 16 rows (a file name without "report", or two equally good
candidates); 3 more were only flagged until it learnt that a link into a component of
the study's project is the same study. I read each flagged report: all 16 contain the
replication's confirmatory results, so none is a pre-data version and no project lacks
a report. The choices and evidence are in [rpp_decisions.csv](rpp_decisions.csv), which
the script applies on every run. One row was linked to the wrong study:
**FLORA-001920** (Marsh, Vachon & Jones 2008) linked the registration of Campbell &
Robert's replication (RP:P study 13, also linked correctly by FLORA-001939); its own
study is RP:P study 12, osf.io/7rtcz, report `FinalReportv3.pdf` (osf.io/sqcwk).

**Holzmeister et al. 2024.** All 26 rows linked the project osf.io/sejyp. Its folder
"Post-Replication Reports" holds one report per study, matched one-to-one to the rows by
the original's first author ([holzmeister_reports.py](holzmeister_reports.py)).

## Other many-study projects in FLoRA

| Replication paper | Rows | What `url_r` holds now | Where the individual reports are |
|---|---:|---|---|
| Boyce et al. 2023, rsos.231240 | 140 | 95 link a report (RPubs, GitHub vboyce/251-254-MA `reports/`, OSF); 45 empty | The issue says no Boyce entries without a report. The repo's `reports/` folder has files for at least sharif2016 and sheppes2011 among the 45 (likely sofer and critcher too, to check). A few links are source files (`.Rmd`, `.qmd`) or a pre-data RPubs page rather than a rendered report. |
| X-Phi Replicability Project, s13164-018-0400-9 | 40 | 34 project pages (set in #33), 6 report files as `…/files/<id>` or `download/<id>` | Each project has a `<Original>_PostReplicationForm` file, the per-study report; the RP:P approach applies directly. osf.io/4ewkh is no longer linked anywhere. |
| SCORE (Nature 2025, s41586-025-10078-y) | 166 | 161 link a report file; 1 a project path (`osf.io/8uc5z/files/jmk9d`); 4 do not resolve publicly (zybuc, 2vmgw, 9bkuf, esw45) | Mostly done; the 5 exceptions need checking. |
| Camerer et al. 2018 (SSRP), s41562-018-0399-z | 21 | each a "Replication Report.pdf" on OSF | Done. |
| Camerer et al. 2016 (EERP), science.aaf0918 | 18 | all the supplementary-materials PDF | Final reports were published at experimentaleconreplications.com/finalreports/&lt;Authors Year&gt;.pdf. The site is offline; the Internet Archive holds copies. |
| Many Labs 1, 1864-9335/a000178 | 8 + 11 | 8 link osf.io/y36m8 (the web supplement PDF); 11 VAL rows have no `doi_r` and the ML1 DOI in `url_r` | No per-effect reports: the paper reports every effect. 8 of the 11 VAL rows repeat the 8 COS pairs. |
| Many Labs 2 (2515245918810225), Many Labs 3 (j.jesp.2015.10.012) | 24, 8 | empty; ML3 the project page | No per-effect reports. |
| Many Labs 5, 2515245920958687 | 9 | empty | Each replication has its own AMPPS 3(3) paper. 7 of the 9 pairs are already in FLoRA under that paper's DOI; Shnabel & Nadler (10.1177/2515245920917334) and Albarracín et al. Exp. 5 (10.1177/2515245920945963) are not. |
| O'Donnell et al. 2021 (scarcity), pnas.2103313118 | 17 | 15 empty, 1 write-up file, 1 project page | Per-study write-ups in the OSF project (e.g. osf.io/74byu holds "Bickel Replication 2 Write Up.docx"). |
| Murphy et al. 2025 (sports science), s40279-025-02201-w | 25 | empty | Not yet checked; not in `META_PAPER_DOIS` either. |
| Ten sensory-marketing replications, fcomm.2022.1048896 | 10 | empty | Not yet checked. |
| RP: Cancer Biology, unfinished Registered Reports, elife.73430 | 5 | empty | No final reports beyond the paper. |

Soto (2019) is out of scope (issue #65). Multi-study single papers (e.g.
jofi.70100, s27550311251361923) are not many-study projects.

## Rerun

From the repository root:

```
python3 -I validation/many-study-reports/rpp_reports.py
python3 -I validation/many-study-reports/holzmeister_reports.py
```

OSF answers are cached in `cache/` here (gitignored); `--refresh` refetches. After the
corrections are applied and flora.csv is synced, a rerun shows the rows as `unchanged`.

## Applying the batches

The edits need an admin sign-in for the validation website: add `FLORA_ADMIN_HANDLE`
and `FLORA_ADMIN_PASSWORD` to `/home/lukas/flora-validation/.env` (gitignored). The
script is on flora-validation's `main`. From the fred-data root, dry run first:

```
git -C /home/lukas/flora-validation fetch -q origin
git -C /home/lukas/flora-validation show origin/main:scripts/flora_admin.py > /tmp/flora_admin.py
python3 /tmp/flora_admin.py --env /home/lukas/flora-validation/.env batch validation/many-study-reports/rpp_url_r_batch.json
```

Then rerun the last line with `--apply --plan CODE`, the code the dry run prints. Not
between 02:00 and 05:00 UTC. The same works for `holzmeister_url_r_batch.json`.
