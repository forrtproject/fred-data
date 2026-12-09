#!/usr/bin/env python3
"""Link each O'Donnell et al. (2021) scarcity row in FLoRA to its replication write-up.

O'Donnell et al. (2021), "Empirical audit and review and an assessment of evidentiary
value in research on the psychological consequences of scarcity", PNAS,
doi:10.1073/pnas.2103313118. The OSF project osf.io/a2e96 has one component per
replicated study, each with a preregistration and a "Write Up" of the results.

The choice per row was made by hand on 2026-12-09 (CHOICES below): the component
named after the original's first author and year, and in it the write-up, not the
preregistration. This script checks that every chosen file still exists in that
component and writes scarcity_report_links.csv and scarcity_changes.json.

Rerun: python3 -I validation/many-study-reports/scarcity_reports.py  (repo root).
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402

DOI_R = '10.1073/pnas.2103313118'
PROJECT = 'a2e96'
OUT_CSV = HERE / 'scarcity_report_links.csv'
OUT_BATCH = HERE / 'scarcity_changes.json'

# FLoRA id -> (component, file id, why); file id None: no report to link.
CHOICES = {
    'FLORA-000507': ('74byu', 'ecvfa', 'the component holds two replications; the row already linked Replication 2, kept'),
    'FLORA-001724': ('9qzhc', 'y34r8', ''),
    'FLORA-001995': ('85sny', 'bn6sk', 'replication of Shah et al. 2012 as replicated in Camerer et al. 2018'),
    'FLORA-002041': ('uh97q', '2pr93', ''),
    'FLORA-002078': (None, None, 'no component for Tully, Hershfield & Meyvis (2015); the result is reported only in '
                                 "the paper's appendix (p. 67)"),
    'FLORA-002079': ('t3bxw', '43nfd', ''),
    'FLORA-002080': ('6nx9z', '4a5ej', ''),
    'FLORA-002082': ('tkfrm', 'zmcsw', ''),
    'FLORA-002084': ('esc5z', 'p7952', ''),
    'FLORA-002086': ('c37ha', '8z3qb', ''),
    'FLORA-002215': ('j6dpm', 'uhaqn', ''),
    'FLORA-002282': ('me6jy', 'xz6bn', 'Shah, Shafir & Mullainathan 2015, Study 6'),
    'FLORA-002293': ('d73z5', 'g6kx3', 'the write-up, not the archived results file'),
    'FLORA-002327': ('k6crn', 'c87tn', 'the component holds two replications; the outcome quote, F(2, 138) = 0.9377, '
                                       'is from Replication 2'),
    'FLORA-002359': ('24qkp', 'at38s', ''),
    'FLORA-002360': ('r4ecg', 'jdfbm', 'the full write-up; a short one beside it reports the same F(1, 497) = 9.75'),
    'FLORA-002362': ('caxsh', '6r7gc', 'the updated write-up; the archived first version is osf.io/nmk8r. Neither '
                                       'contains the quoted F(1, 1408) = 1.57: check the outcome quote'),
}


def main():
    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if r['doi_r'].strip().lower() == DOI_R]
    missing = set(CHOICES) - {r['id'] for r in rows}
    unknown = [r['id'] for r in rows if r['id'] not in CHOICES]
    if missing or unknown:
        sys.exit(f'CHOICES out of date: not in flora.csv {sorted(missing)}, not chosen {unknown}')
    out, batch = [], []
    for row in rows:
        component, guid, why = CHOICES[row['id']]
        current = row['url_r'].strip()
        name, status = '', 'flag: no individual report'
        if guid:
            match = [f for f in osf.osf_files(component) if f.get('guid') == guid]
            if not match:
                status = 'flag: chosen file no longer in the component'
            else:
                name = match[0]['path']
                proposed = f'https://osf.io/{guid}'
                status = 'unchanged' if current.rstrip('/').lower() == proposed else 'change'
        proposed = f'https://osf.io/{guid}' if guid else ''
        title = osf.resolve_guid(component)[1]['attributes']['title'] if component else ''
        out.append({'id': row['id'], 'doi_o': row['doi_o'], 'component': f'https://osf.io/{component}' if component else '',
                    'component_title': title, 'current_url_r': current, 'proposed_url_r': proposed,
                    'report_file': name, 'status': status, 'note': why})
        if status == 'change':
            batch.append({'action': 'edit', 'id': row['id'], 'set': {'url_r': proposed},
                          'note': (f"Link this study's own write-up (fred-data#65): \"{name.lstrip('/')}\" in "
                                   f"component osf.io/{component} of osf.io/{PROJECT}"
                                   + (f"; {why}" if why else '') + f"; was {current}")[:500]})
        print(f"{row['id']:14} {status:30} {proposed:24} {name}"[:160])
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    OUT_BATCH.write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{len(rows)} rows, {len(batch)} changes')


if __name__ == '__main__':
    main()
