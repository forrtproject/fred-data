#!/usr/bin/env python3
"""Check that every SCORE row in FLoRA links a public replication report.

SCORE rows (source SCORE; the Nature 2025 paper, doi:10.1038/s41586-025-10078-y, in
alt_identifier_r) link one OSF report each. For every such row: a link to a file is
fine; a file link written as osf.io/<node>/files/<id> becomes the file's own page
osf.io/<id>; a link OSF answers with "gone" or "private" is flagged, with the reason.
Writes score_report_links.csv and score_changes.json.

Rerun: python3 -I validation/many-study-reports/score_reports.py  (repo root).
"""
import csv
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402

SCORE_DOI = '10.1038/s41586-025-10078-y'
OUT_CSV = HERE / 'score_report_links.csv'
OUT_BATCH = HERE / 'score_changes.json'

# Reviewed 2026-12-09: reports OSF has deleted (HTTP 410). Each belongs to a SCORE
# replication run by COS that pooled several teams' data; the COS project keeps data and
# code but no report, so there is nothing to link. Left for a decision.
GONE = {
    'FLORA-002867': 'COS secondary-data replication osf.io/u5d2y (Armon 2013, y7g1) has no report file',
    'FLORA-002886': 'none of the four Yang 2013 replication reports (osf.io/jsy47, 6vhnz, eumv2, r924g) has the '
                    'quoted numbers (WTP 0.1202209, n = 320); no COS project for it is listed in SCORE data',
    'FLORA-002893': 'COS replication osf.io/ndbrp (King 2017, 40z0) pools two teams\' data, as the outcome quote '
                    'says, and has no report file',
    'FLORA-002906': 'COS replication osf.io/g6fkp (Ku 2014, 4930) pools four teams\' data and has no report file',
}


def http_status(url):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers=osf.UA), timeout=60).status
    except urllib.error.HTTPError as e:
        return e.code


def main():
    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f)
                if r['source'] == 'SCORE' or SCORE_DOI in r['alt_identifier_r'].lower()
                or r['doi_r'].strip().lower() == SCORE_DOI]
    out, batch = [], []
    for row in rows:
        current = row['url_r'].strip()
        nested = re.search(r'osf\.io/[a-z0-9]{5}/files/(?:osfstorage/)?([a-z0-9]{5})(?![a-z0-9])', current, re.I)
        plain = re.fullmatch(r'https?://osf\.io/([a-z0-9]{5})/?', current, re.I)
        guid = (nested or plain or [None, None])[1]
        guid = guid.lower() if guid else None
        kind, data = osf.resolve_guid(guid) if guid else (None, None)
        name = (data or {}).get('attributes', {}).get('name', '')
        proposed, note = '', ''
        if kind == 'files':
            proposed = f'https://osf.io/{guid}'
            status = 'unchanged' if current.rstrip('/').lower() == proposed else 'change'
        elif kind:
            status = f'flag: links an OSF {kind[:-1]}, not a file'
        elif guid:
            status = f'flag: OSF answers {http_status(f"{osf.API}/guids/{guid}/")}'
            note = GONE.get(row['id'], '')
        else:
            status = 'flag: no OSF link'
        out.append({'id': row['id'], 'doi_o': row['doi_o'], 'doi_r': row['doi_r'], 'current_url_r': current,
                    'proposed_url_r': proposed, 'report_file': name, 'status': status, 'note': note})
        if status == 'change':
            batch.append({'action': 'edit', 'id': row['id'], 'set': {'url_r': proposed},
                          'note': f"The report file's own page (fred-data#65): \"{name}\"; was {current}"[:500]})
        if status != 'unchanged':
            print(f"{row['id']:14} {status:30} {proposed or note}"[:200])
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    OUT_BATCH.write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{len(rows)} rows, {sum(r["status"] == "unchanged" for r in out)} link a report, {len(batch)} changes')


if __name__ == '__main__':
    main()
