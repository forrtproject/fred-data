#!/usr/bin/env python3
"""Link each Holzmeister et al. (2024) row in FLoRA to its study's replication report.

Holzmeister et al. 2024 (doi:10.1038/s41562-024-02062-9) replicated 26 PNAS studies;
every FLoRA row links the shared project osf.io/sejyp. Its "Post-Replication Reports"
folder holds one "Replication of <first author> ....pdf" per study. A row is matched to
the file named after its original's first author; anything not matched exactly once is
flagged. Writes holzmeister_report_links.csv and holzmeister_url_r_batch.json (format of
flora-validation's scripts/flora_admin.py batch).

Rerun: python3 -I validation/many-study-reports/holzmeister_reports.py  (repo root).
"""
import csv
import json
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402  (shared, cached OSF access)

DOI_R = '10.1038/s41562-024-02062-9'
PROJECT = 'sejyp'
FOLDER = 'Post-Replication Reports'
OUT_CSV = HERE / 'holzmeister_report_links.csv'
OUT_BATCH = HERE / 'holzmeister_url_r_batch.json'


def plain(text):
    text = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode()
    return ''.join(c for c in text.lower() if c.isalpha())


def main():
    files = [f for f in osf.osf_files(PROJECT) if f['path'].startswith(f'/{FOLDER}/')]
    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if r['doi_r'].strip().lower() == DOI_R]
    out, batch = [], []
    for row in rows:
        authors = json.loads(row['author_o'] or '[]')
        first = plain(authors[0].get('family')) if authors else ''
        hits = [f for f in files if first and plain(f['name'].removeprefix('Replication of ')).startswith(first)]
        guid = osf.file_guid(hits[0]) if len(hits) == 1 else None
        proposed = f'https://osf.io/{guid}' if guid else ''
        if len(hits) != 1:
            status = f'flag: {len(hits)} matching reports'
        elif row['url_r'].strip().rstrip('/').lower() == proposed.lower():
            status = 'unchanged'
        else:
            status = 'change'
        out.append({'id': row['id'], 'doi_o': row['doi_o'], 'first_author_o': authors[0].get('family') if authors else '',
                    'current_url_r': row['url_r'], 'proposed_url_r': proposed,
                    'report_file': '; '.join(f['path'] for f in hits), 'status': status})
        if status == 'change':
            batch.append({'action': 'edit', 'id': row['id'], 'set': {'url_r': proposed},
                          'note': (f"Link this study's own replication report (fred-data#65): "
                                   f"\"{hits[0]['path'].lstrip('/')}\" in the Holzmeister et al. 2024 "
                                   f"project osf.io/{PROJECT}; was {row['url_r']}")})
        print(f"{row['id']:14} {status:22} {proposed:24} {out[-1]['report_file']}")
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    OUT_BATCH.write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    used = {o['report_file'] for o in out}
    unused = [f['name'] for f in files if f['path'] not in used]
    print(f'{len(rows)} rows, {len(files)} report files, {len(batch)} changes; files not used: {unused or "none"}')


if __name__ == '__main__':
    main()
