#!/usr/bin/env python3
"""Many Labs 1 rows: repair the validated entries and list their duplicates.

Klein et al. (2014), "Investigating Variation in Replicability: A 'Many Labs'
Replication Project", doi:10.1027/1864-9335/a000178, reports all its replications in
the one paper; its web supplement (osf.io/y36m8) gives each effect in detail. FLoRA has
these rows twice: from the COS sheet (doi_r set, url_r the supplement) and from the
validated entries (VAL-), which carry the paper's DOI in url_r and no doi_r.

  * a VAL row whose original is also a COS row with the same outcome is a duplicate.
    flora_admin.py cannot exclude validated records, and excluding the COS pair would
    take the repaired VAL rows with it, so these are listed, not changed here: a
    validated entry is taken out by rejecting it in the website's resolution form;
  * any other VAL row gets the paper as doi_r and the supplement as url_r, like the
    COS rows.
Writes ml1_report_links.csv and ml1_changes.json.

Rerun: python3 -I validation/many-study-reports/ml1_reports.py  (repo root).
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402

DOI_R = '10.1027/1864-9335/a000178'
SUPPLEMENT = 'https://osf.io/y36m8'   # ML.web.Supplement.pdf in osf.io/wx7ck
OUT_CSV = HERE / 'ml1_report_links.csv'
OUT_BATCH = HERE / 'ml1_changes.json'


def main():
    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        flora = list(csv.DictReader(f))
    cos = {r['doi_o'].lower(): r for r in flora if r['doi_r'].strip().lower() == DOI_R}
    broken = [r for r in flora if r['doi_r'].strip() in ('', 'NA')
              and r['url_r'].strip().lower().removeprefix('https://doi.org/') == DOI_R]
    out, batch = [], []
    for row in broken:
        twin = cos.get(row['doi_o'].lower())
        if twin and twin['outcome'] == row['outcome']:
            status = 'duplicate: reject in resolution form'
        elif twin:
            status = 'flag: duplicate with another outcome'
        else:
            status = 'change'
            batch.append({'action': 'edit', 'id': row['id'], 'set': {'doi_r': DOI_R, 'url_r': SUPPLEMENT},
                          'note': (f"Many Labs 1 (fred-data#65): the paper's DOI {DOI_R} was in url_r and doi_r "
                                   f"was empty; doi_r is the paper and url_r its web supplement "
                                   f"(ML.web.Supplement.pdf), as on the COS rows of Many Labs 1")})
        out.append({'id': row['id'], 'doi_o': row['doi_o'], 'outcome': row['outcome'], 'status': status,
                    'twin': f"{twin['id']} ({twin['outcome']})" if twin else ''})
        print(f"{row['id']:12} {status:32} {out[-1]['twin']}")
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    OUT_BATCH.write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{len(cos)} COS rows, {len(broken)} validated rows without doi_r, {len(batch)} changes')


if __name__ == '__main__':
    main()
