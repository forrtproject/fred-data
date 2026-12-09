#!/usr/bin/env python3
"""Changes for the two papers whose reports were found by hand on 2026-12-09.

  sports:  Murphy et al. (2025), "Estimating the Replicability of Sports and Exercise
           Science Research", Sports Medicine, doi:10.1007/s40279-025-02201-w
  sensory: "Evaluating replicability of ten influential research on sensory marketing",
           Frontiers in Communication (2022), doi:10.3389/fcomm.2022.1048896

<name>_choices.csv holds the reviewed choice per FLoRA row (id, proposed_url,
file_name_or_title, evidence, status). This script checks each choice still answers (an
OSF id must be a public file or registration) and that the row still exists, and writes
<name>_changes.json. Only status "ok" becomes a change.

Rerun: python3 -I validation/many-study-reports/delegated_reports.py  (repo root).
"""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402

PAPERS = {'sports': '10.1007/s40279-025-02201-w', 'sensory': '10.3389/fcomm.2022.1048896'}


def main():
    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        flora = {r['id']: r for r in csv.DictReader(f)}
    for name, doi_r in PAPERS.items():
        with (HERE / f'{name}_choices.csv').open(newline='', encoding='utf-8') as f:
            choices = list(csv.DictReader(f))
        rows = {i for i, r in flora.items() if r['doi_r'].strip().lower() == doi_r}
        chosen = {c['id'] for c in choices}
        if rows != chosen:
            sys.exit(f'{name}: choices out of date: missing {sorted(rows - chosen)}, gone {sorted(chosen - rows)}')
        batch = []
        for c in choices:
            if c['status'] != 'ok':
                continue
            url = c['proposed_url'].strip()
            m = re.fullmatch(r'https://osf\.io/([a-z0-9]{5})', url)
            # A file, or a registration whose form is the report (the sports
            # centre's post-completion Replication Recipe).
            if m and osf.resolve_guid(m[1])[0] not in ('files', 'registrations'):
                sys.exit(f"{name}: {c['id']}: {url} is not a public OSF file or registration")
            current = flora[c['id']]['url_r'].strip()
            if current.rstrip('/').lower() == url.lower():
                continue
            batch.append({'action': 'edit', 'id': c['id'], 'set': {'url_r': url},
                          'note': (f"Link this study's own report (fred-data#65): \"{c['file_name_or_title']}\"; "
                                   f"{c['evidence']}; was {current}")[:500]})
        (HERE / f'{name}_changes.json').write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n',
                                                   encoding='utf-8')
        counts = {}
        for c in choices:
            counts[c['status']] = counts.get(c['status'], 0) + 1
        print(f'{name}: {len(choices)} rows {counts}, {len(batch)} changes')


if __name__ == '__main__':
    main()
