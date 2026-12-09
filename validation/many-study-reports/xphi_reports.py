#!/usr/bin/env python3
"""Link each X-Phi Replicability Project row in FLoRA to its study's report.

Cova et al. (2018), "Estimating the Reproducibility of Experimental Philosophy",
doi:10.1007/s13164-018-0400-9. Each replication has an OSF project; its report is the
team's "<Original>_PostReplicationForm" file. Issue #33 set url_r to the project pages
(and one dataset, osf.io/4ewkh, was removed); issue #65 asks for the report itself.

For every X-Phi row: an OSF project link -> the project's post-replication form (or,
failing that, the report rpp_reports.pick finds); a file link in another form
(osf.io/<node>/files/<id>, osf.io/download/<id>) -> the file's own page osf.io/<id>.
Flagged rows are left for review. Writes xphi_report_links.csv and xphi_changes.json.

Rerun: python3 -I validation/many-study-reports/xphi_reports.py  (repo root).
"""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402

DOI_R = '10.1007/s13164-018-0400-9'
OUT_CSV = HERE / 'xphi_report_links.csv'
OUT_BATCH = HERE / 'xphi_changes.json'
FORM = re.compile(r'post[-_ ]?replication[-_ ]?form', re.I)
# Reviewed 2026-12-09: projects whose report is not called a post-replication form.
# id -> file id; accepted only while the script still picks that same file.
REVIEWED = {
    'FLORA-001739': 'udhk6',   # "Replication Report Sytsma & Machery 2010.pdf"
    'FLORA-001766': 'qx6t5',   # "XPhiReplicability_PostCompletionForm.pdf", the same form
    'FLORA-001780': '6mjf5',   # "[Report]/XPhi Replicability Project Report.docx"
    'FLORA-002052': '6r74y',   # "RoxboroughCumby2009-Results.pdf"; the rest are materials and a pre-replication form
    'FLORA-002177': 'wbtxu',   # "Postreplicationreport.pdf"
    'FLORA-002186': 'mjvsd',   # "Paxton, Ungar, Greene (2012) Replication report.docx"
    'FLORA-002233': 'mr3nb',   # "Replication Report/Replication-Report-Knobe-Burra.docx"
}


def link_ids(url):
    """(node, file) named by an OSF url; either may be None."""
    m = re.search(r'osf\.io/download/([a-z0-9]{5})', url, re.I)
    if m:
        return None, m[1].lower()
    m = re.search(r'osf\.io/([a-z0-9]{5})(?:/files/(?:osfstorage/)?([a-z0-9]{5,}))?', url, re.I)
    return (m[1].lower(), (m[2] or '').lower() or None) if m else (None, None)


def main():
    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if r['doi_r'].strip().lower() == DOI_R]
    out, batch = [], []
    for row in rows:
        current = row['url_r'].strip()
        node, file_id = link_ids(current)
        guid, path, status, project = None, '', '', ''
        if file_id:
            kind, data = osf.resolve_guid(file_id)
            if kind == 'files':
                guid, path = file_id, data['attributes']['name']
                project = data['relationships']['target']['data']['id']
                status = 'ok' if FORM.search(path) else 'flag: linked file is not a post-replication form'
            else:
                status = 'flag: file link does not resolve'
        elif node:
            kind, data = osf.resolve_guid(node)
            if kind == 'files':
                guid, path, status = node, data['attributes']['name'], 'ok'
                project = data['relationships']['target']['data']['id']
            elif kind == 'nodes':
                project = node
                files = osf.osf_files(node)
                forms = [f for f in files if FORM.search(f['name'])]
                if len(forms) == 1:
                    chosen, status = forms[0], 'ok'
                elif forms:
                    forms.sort(key=lambda f: (f['name'].lower().endswith('.pdf'), f['modified']), reverse=True)
                    stems = {f['name'].rsplit('.', 1)[0].lower() for f in forms}
                    chosen = forms[0]
                    status = 'ok' if len(stems) == 1 else 'flag: several post-replication forms'
                else:
                    chosen, status, _ = osf.pick(files)
                    status = 'flag: no post-replication form; ' + status
                if chosen:
                    guid, path = osf.file_guid(chosen), chosen['path']
            else:
                status = 'flag: link does not resolve'
        else:
            status = 'flag: not an OSF link'
        proposed = f'https://osf.io/{guid}' if guid else ''
        if status.startswith('flag') and guid and REVIEWED.get(row['id']) == guid:
            status = 'ok'
        if status == 'ok':
            status = 'unchanged' if current.rstrip('/').lower() == proposed.lower() else 'change'
        out.append({'id': row['id'], 'doi_o': row['doi_o'], 'project': f'https://osf.io/{project}' if project else '',
                    'current_url_r': current, 'proposed_url_r': proposed, 'report_file': path, 'status': status})
        if status == 'change':
            batch.append({'action': 'edit', 'id': row['id'], 'set': {'url_r': proposed},
                          'note': (f"Link this study's own report (fred-data#65): file "
                                   f"\"{path.lstrip('/')}\" in X-Phi project osf.io/{project}; was {current}")[:500]})
        print(f"{row['id']:14} {status:40} {proposed:24} {path}"[:170])
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    OUT_BATCH.write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{len(rows)} rows, {len(batch)} changes')


if __name__ == '__main__':
    main()
