#!/usr/bin/env python3
"""Link each Camerer et al. (2016) row in FLoRA to its study's EERP final report.

Camerer et al. (2016), "Evaluating replicability of laboratory experiments in
economics", Science, doi:10.1126/science.aaf0918. Every row linked the paper's
supplementary materials. The Experimental Economics Replication Project put one final
report per study, "<Authors Year>.pdf", on its (now offline) website and in the OSF
project osf.io/bzm54, one component per study. The OSF files were checked on
2026-12-09 to be byte-identical to the website's archived reports and matched to the
originals by the archived report list (web.archive.org capture 20231002222044 of
experimentaleconreplications.com/replicationreports.html) and by each report's title
page. The pre-replication reports in the "Materials" component are not used. bzm54 has no
registration, so the rows link the Wayback Machine's capture of the website's report,
checked here to be the same file as the OSF copy.

This script checks that every chosen file still resolves, sits under osf.io/bzm54 and is
named after the row's original first author. Writes camerer2016_report_links.csv and
camerer2016_changes.json.

Rerun: python3 -I validation/many-study-reports/camerer2016_reports.py  (repo root).
"""
import csv
import json
import re
import sys
import unicodedata
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402

DOI_R = '10.1126/science.aaf0918'
PROJECT = 'bzm54'
SITE = 'http://experimentaleconreplications.com/finalreports/'
OUT_CSV = HERE / 'camerer2016_report_links.csv'
OUT_BATCH = HERE / 'camerer2016_changes.json'

# FLoRA id -> (OSF file id, file name, Wayback capture of the website's copy)
CHOICES = {
    'FLORA-002089': ('b8pwq', 'Ericson & Fuster 2011.pdf', '20230714034107'),
    'FLORA-002090': ('nd2fk', 'Kuziemko et al. 2014.pdf', '20220126152317'),
    'FLORA-002337': ('yjpzs', 'Abeler et al. 2011.pdf', '20231116060415'),
    'FLORA-002338': ('d78na', 'Dulleck et al. 2011.pdf', '20220126152350'),
    'FLORA-002339': ('p42wa', 'Huck et al. 2011.pdf', '20220126152346'),
    'FLORA-002340': ('h3yw6', 'Kogan et al. 2011.pdf', '20220126152353'),
    'FLORA-002341': ('rycnp', 'Charness & Dufwenberg 2011.pdf', '20220126152421'),
    'FLORA-002342': ('pujg2', 'Chen & Chen 2011.pdf', '20220126152418'),
    'FLORA-002343': ('xga9p', 'Ifcher & Zarghamee 2011.pdf', '20220126152426'),
    'FLORA-002344': ('mxrnp', 'Friedman & Oprea 2012.pdf', '20220126152544'),
    'FLORA-002345': ('kr7sm', 'Fudenberg et al. 2012.pdf', '20220126152342'),
    'FLORA-002346': ('8esfd', 'Bartling et al. 2012.pdf', '20220126152348'),
    'FLORA-002347': ('d89fx', 'Kirchler et al. 2012.pdf', '20220126152416'),
    'FLORA-002348': ('7edwb', 'Kessler & Roth 2012.pdf', '20231203193853'),
    'FLORA-002349': ('a8c36', 'Ambrus & Greiner 2012.pdf', '20220126152402'),
    'FLORA-002350': ('sw98r', 'Fehr et al. 2013.pdf', '20220126152339'),
    'FLORA-002351': ('ysqft', 'de Clippel et al. 2014.pdf', '20220126152408'),
    'FLORA-002352': ('rf7zq', 'Duffy & Puzzello 2014.pdf', '20220126152409'),
}


def plain(text):
    text = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z]', '', text.lower())


def main():
    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if r['doi_r'].strip().lower() == DOI_R]
    unknown = [r['id'] for r in rows if r['id'] not in CHOICES]
    if unknown or len(rows) != len(CHOICES):
        sys.exit(f'CHOICES out of date: not chosen {unknown}; {len(rows)} rows, {len(CHOICES)} choices')
    out, batch = [], []
    for row in rows:
        guid, name, stamp = CHOICES[row['id']]
        kind, data = osf.resolve_guid(guid)
        family = (json.loads(row['author_o'] or '[]') or [{}])[0].get('family', '')
        problems = []
        if kind != 'files' or data['attributes']['name'] != name:
            problems.append('file id no longer resolves to ' + name)
        else:
            component = data['relationships']['target']['data']['id']
            if PROJECT not in osf.lineage(component):
                problems.append(f'file is not under osf.io/{PROJECT}')
            if not (plain(family) in plain(name) or plain(name.split()[0]) in plain(family)):
                problems.append(f'file name does not name {family}')
        # osf.io/bzm54 has no registration, so it is not archived for good; the
        # Wayback Machine's copy of the website's report is, and must be the same file.
        site = SITE + urllib.parse.quote(name)
        proposed = f'https://web.archive.org/web/{stamp}/{site}'
        archived = osf.get(f'https://web.archive.org/web/{stamp}id_/{site}', binary=True)
        if not problems and archived != osf.get(f'https://osf.io/download/{guid}/', binary=True):
            problems.append(f'Wayback capture {stamp} differs from osf.io/{guid}')
        current = row['url_r'].strip()
        status = ('flag: ' + '; '.join(problems)) if problems else \
            ('unchanged' if current.rstrip('/').lower() == proposed else 'change')
        out.append({'id': row['id'], 'doi_o': row['doi_o'], 'first_author_o': family, 'current_url_r': current,
                    'proposed_url_r': proposed, 'report_file': name, 'status': status})
        if status == 'change':
            batch.append({'action': 'edit', 'id': row['id'], 'set': {'url_r': proposed},
                          'note': (f"Link this study's own final report (fred-data#65): EERP report \"{name}\" from "
                                   f"the project's website (offline), as archived by the Wayback Machine; the same "
                                   f"file as osf.io/{guid} in osf.io/{PROJECT}, which has no registration; "
                                   f"was the paper's supplementary materials, {current}")[:500]})
        print(f"{row['id']:14} {status:12} {proposed}")
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    OUT_BATCH.write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{len(rows)} rows, {len(batch)} changes')


if __name__ == '__main__':
    main()
