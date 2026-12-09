#!/usr/bin/env python3
"""Many Labs 5 rows: link the individual paper, or exclude the duplicate.

Ebersole et al. (2020), "Many Labs 5: Testing Pre-Data-Collection Peer Review as an
Intervention to Increase Replicability", doi:10.1177/2515245920958687, summarises ten
replications, each published as its own paper in AMPPS 3(3). FLoRA has nine rows under
the summary paper. Seven originals are already in FLoRA under their individual paper:
those summary rows are duplicates and are excluded (pair only). The other two get the
individual paper as doi_r, keeping the summary paper's DOI in alt_identifier_r. Every
other row citing an individual Many Labs 5 paper also gets the summary paper's DOI in
alt_identifier_r, so the whole project can be found by that DOI.

Every individual paper below is checked against Crossref (its title must name the
original's first author) and every twin against flora.csv. Writes ml5_report_links.csv
and ml5_changes.json.

Rerun: python3 -I validation/many-study-reports/ml5_reports.py  (repo root).
"""
import csv
import json
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402  (cached HTTP)

DOI_R = '10.1177/2515245920958687'
OUT_CSV = HERE / 'ml5_report_links.csv'
OUT_BATCH = HERE / 'ml5_changes.json'

# original DOI -> individual ML5 paper (Crossref, AMPPS 3(3), checked 2026-12-09)
PAPERS = {
    '10.1037/0022-3514.94.1.116': '10.1177/2515245920917334',        # Shnabel & Nadler, Study 4
    '10.1037/0022-3514.94.1.16': '10.1177/2515245919885609',         # Payne, Burkley & Stokes, Study 4
    '10.1037/0022-3514.94.4.579': '10.1177/2515245920916513',        # Förster, Liberman & Kuschel, Study 1
    '10.1037/0022-3514.94.4.600': '10.1177/2515245920927643',        # van Dijk et al.
    '10.1037/0022-3514.95.2.293': '10.1177/2515245918785165',        # Risen & Gilovich
    '10.1111/j.1467-9280.2008.02045.x': '10.1177/2515245920917931',  # Vohs & Schooler, Exp. 1
    '10.1111/j.1467-9280.2008.02072.x': '10.1177/2515245919870737',  # Crosby, Monin & Richardson
    '10.1111/j.1467-9280.2008.02081.x': '10.1177/2515245920953350',  # LoBue & DeLoache
}
# Albarracín et al. (2008) has two ML5 papers. The summary row is coded "mixed"
# (effect under the revised protocol only), which is Experiment 5's result
# ("smaller than ... originally ... and larger than ... Frank et al."); Experiment 7's
# paper (10.1177/2515245920925750, no effect) is in FLoRA as FLORA-001000, coded "failed".
ALBARRACIN = ('10.1037/a0012833', '10.1177/2515245920945963')
ALBARRACIN_EXP7 = '10.1177/2515245920925750'


def with_ml5(alt):
    ids = [a.strip() for a in alt.split(',') if a.strip() and a.strip() != 'NA']
    return ', '.join(dict.fromkeys(ids + [DOI_R]))


def plain(text):
    return unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode().lower()


def main():
    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        flora = list(csv.DictReader(f))
    rows = [r for r in flora if r['doi_r'].strip().lower() == DOI_R]
    papers = dict(PAPERS, **{ALBARRACIN[0]: ALBARRACIN[1]})
    out, batch = [], []
    for row in rows:
        doi_o = row['doi_o'].lower()
        paper = papers.get(doi_o)
        first = (json.loads(row['author_o'] or '[]') or [{}])[0].get('family', '')
        status, twin, title = 'flag: no individual paper known', None, ''
        if paper:
            meta = osf.get(f'https://api.crossref.org/works/{paper}')
            title = (meta or {}).get('message', {}).get('title', [''])[0]
            twins = [r for r in flora if r['doi_o'].lower() == doi_o and r['doi_r'].lower() == paper]
            if plain(first) not in plain(title):
                status = 'flag: Crossref title does not name the original'
            elif twins:
                twin, status = twins[0], 'exclude'
            else:
                status = 'change'
        url = f'https://doi.org/{paper}' if paper else ''
        out.append({'id': row['id'], 'doi_o': row['doi_o'], 'outcome': row['outcome'],
                    'individual_paper': url, 'paper_title': title, 'status': status,
                    'twin': f"{twin['id']} ({twin['outcome']})" if twin else ''})
        if status == 'change':
            alt = with_ml5(row['alt_identifier_r'])
            batch.append({'action': 'edit', 'id': row['id'], 'set': {'doi_r': paper, 'alt_identifier_r': alt},
                          'note': (f"Cite this replication's own report (fred-data#65): its Many Labs 5 paper, "
                                   f"\"{title}\" ({url}), which is not otherwise in FLoRA; the summary paper {DOI_R} moves to alt_identifier_r"
                                   + ('; the summary row\'s "mixed" outcome matches Experiment 5, not Experiment 7 '
                                      '(FLORA-001000)' if doi_o == ALBARRACIN[0] else '')
                                   )[:500]})
        elif status == 'exclude':
            batch.append({'action': 'exclude', 'id': row['id'], 'scope': 'pair',
                          'reason': (f"Duplicate (fred-data#65): this Many Labs 5 replication is in FLoRA under its own "
                                     f"paper, {twin['id']} ({url}, \"{title}\"); the summary paper's row adds nothing. "
                                     f"Outcomes: summary {row['outcome']}, individual paper {twin['outcome']}")[:500]})
        print(f"{row['id']:14} {status:12} {url:42} {out[-1]['twin']}")
    for row in flora:
        paper = row['doi_r'].strip().lower()
        if paper not in set(papers.values()) | {ALBARRACIN_EXP7} or DOI_R in row['alt_identifier_r'].lower():
            continue
        title = osf.get(f'https://api.crossref.org/works/{paper}')['message']['title'][0]
        if not title.startswith('Many Labs 5:'):
            sys.exit(f'{paper} is not a Many Labs 5 paper: {title}')
        out.append({'id': row['id'], 'doi_o': row['doi_o'], 'outcome': row['outcome'],
                    'individual_paper': f'https://doi.org/{paper}', 'paper_title': title,
                    'status': 'add summary DOI', 'twin': ''})
        batch.append({'action': 'edit', 'id': row['id'], 'set': {'alt_identifier_r': with_ml5(row['alt_identifier_r'])},
                      'note': (f"Mark this replication as part of Many Labs 5 (fred-data#65): its paper, \"{title}\", "
                               f"is one of the project's individual reports; add the summary paper {DOI_R} to alt_identifier_r")[:500]})
        print(f"{row['id']:14} add summary DOI  https://doi.org/{paper}")
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    OUT_BATCH.write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{len(rows)} rows, {len(batch)} changes')


if __name__ == '__main__':
    main()
