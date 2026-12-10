#!/usr/bin/env python3
"""Build the one FLoRA change file for issue #65 from every many-study project.

Runs each project's script (their OSF and web answers are cached, so a rerun is quick),
then merges their changes into flora_changes.json, in the batch format of
flora-validation's scripts/flora_admin.py, and flora_changes.csv, the same changes as a
table to read. Before writing, it checks that
  * every record is changed at most once and exists in output/flora.csv,
  * every note or reason is 3 to 500 characters,
  * every new url_r answers: an OSF id is a public file, a DOI is in Crossref, any
    other link returns HTTP 200.
flora_admin.py takes at most 200 changes per batch, so the file is also written in
parts of at most 200 (flora_changes.part1.json, ...), slices of the same list.

Rerun: python3 -I validation/many-study-reports/build_changes.py  (repo root);
--no-run merges the projects' last outputs without rerunning their scripts.
"""
import argparse
import csv
import json
import re
import subprocess
import sys
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402

# (label, script, change file, the project's doi_r) in the order the changes are listed
PROJECTS = [
    ('RP:P', 'rpp_reports.py', 'rpp_url_r_batch.json', '10.1126/science.aac4716'),
    ('Holzmeister 2024', 'holzmeister_reports.py', 'holzmeister_url_r_batch.json', '10.1038/s41562-024-02062-9'),
    ('Boyce 2023', 'boyce_reports.py', 'boyce_changes.json', '10.1098/rsos.231240'),
    ('X-Phi', 'xphi_reports.py', 'xphi_changes.json', '10.1007/s13164-018-0400-9'),
    ('Camerer 2016', 'camerer2016_reports.py', 'camerer2016_changes.json', '10.1126/science.aaf0918'),
    ('Scarcity (PNAS 2021)', 'scarcity_reports.py', 'scarcity_changes.json', '10.1073/pnas.2103313118'),
    ('Many Labs 5', 'ml5_reports.py', 'ml5_changes.json', '10.1177/2515245920958687'),
    ('Many Labs 1', 'ml1_reports.py', 'ml1_changes.json', '10.1027/1864-9335/a000178'),
    ('SCORE', 'score_reports.py', 'score_changes.json', '10.1038/s41586-025-10078-y'),
    ('Sports science (2025)', 'delegated_reports.py', 'sports_changes.json', '10.1007/s40279-025-02201-w'),
    ('Sensory marketing (2022)', 'delegated_reports.py', 'sensory_changes.json', '10.3389/fcomm.2022.1048896'),
]
OUT_LIVE = HERE / 'osf_live_only.csv'
# A registered file of the same name as the linked live file is often an earlier,
# pre-data version (Holzmeister et al.'s 2021 registration holds the plans). Linked only
# when read: live file id -> what the registered version was found to hold.
# Rows whose link is wrong, not merely undurable, and is decided elsewhere.
LEAVE = {
    'FLORA-001873': "links another replication's report (fred-data#182)",
}
REVIEWED_OTHER_VERSION = {
    'y36m8': 'the registered Feb 2014 version of the Many Labs 1 web supplement, with every effect\'s results',
}
OUT_JSON = HERE / 'flora_changes.json'
OUT_CSV = HERE / 'flora_changes.csv'
BATCH_MAX = 200


def link_answers(url):
    """'' if the link is a live report location, else why not."""
    m = re.fullmatch(r'https://osf\.io/([a-z0-9]{5})', url)
    if m:
        kind, _ = osf.resolve_guid(m[1])
        return '' if kind in ('files', 'registrations') else f'OSF id is {kind or "not public"}, not a file'
    if re.fullmatch(r'https://osf\.io/[a-z0-9]{5}/files/osfstorage/[0-9a-f]{24}', url):
        return ''   # a registered file without a short id; its registration was checked
    m = re.fullmatch(r'https://doi\.org/(10\..+)', url)
    if m:
        return '' if osf.get(f'https://api.crossref.org/works/{m[1]}') else 'DOI not in Crossref'
    try:   # cached, and retried when throttled (the Wayback Machine throttles)
        return '' if osf.get(url, binary=True) else 'not found (HTTP 4xx)'
    except urllib.error.HTTPError as e:
        return f'HTTP {e.code}'
    except urllib.error.URLError as e:
        return f'unreachable ({e.reason})'


def live_file(url):
    """The OSF file a url_r links, as osf.registered_copy wants it, if it sits in a
    live project rather than in a registration."""
    m = re.fullmatch(r'https?://osf\.io/([a-z0-9]{5})/?', url.strip(), re.I)
    kind, d = osf.resolve_guid(m[1]) if m else (None, None)
    target = ((d or {}).get('relationships', {}).get('target', {}).get('data') or {}) if kind == 'files' else {}
    if target.get('type') != 'nodes':
        return None
    a = d['attributes']
    return dict(node=target['id'], name=a['name'], guid=a.get('guid'),
                sha256=((a.get('extra') or {}).get('hashes') or {}).get('sha256'))


def licence(nid):
    """(top-level project, licence name) of the OSF component nid: its own licence, or
    the top-level project's when it sets none. Copying a report into a FORRT-owned
    registration needs an open licence or the owners' permission."""
    d = osf.get(f'https://api.osf.io/v2/nodes/{nid}/?embed=license&embed=root')['data']
    root = d['embeds']['root']['data']['id']
    lic = d['embeds'].get('license', {}).get('data')
    if not lic and root != nid:
        top = osf.get(f'https://api.osf.io/v2/nodes/{root}/?embed=license')['data']
        lic = top.get('embeds', {}).get('license', {}).get('data')
    return root, lic['attributes']['name'] if lic else 'none set'


def registered_pass(flora, changes, table):
    """Only registrations are archived for good, so every report that would stay linked
    as a file in a live OSF project is relinked to its copy in a registration of that
    project. Reports with no identical registered copy stay as they are and are listed
    in osf_live_only.csv."""
    by_id = {c['id']: (c, t) for c, t in zip(changes, table)}
    live_only = []
    for label, _, _, doi_r in PROJECTS:
        # The project's rows, including those a change moves into it (Many Labs 1's
        # validated entries get its doi_r).
        for row in (r for r in flora.values() if doi_r in (
                r['doi_r'].strip().lower(),
                ((by_id.get(r['id'], ({},))[0].get('set') or {}).get('doi_r') or '').lower())):
            if row['id'] in LEAVE:
                continue
            change, line = by_id.get(row['id'], (None, None))
            if change and change['action'] != 'edit':
                continue
            url = ((change or {}).get('set') or {}).get('url_r') or row['url_r']
            f = live_file(url)
            if not f:
                continue
            copy, how = osf.registered_copy(f)
            reviewed = REVIEWED_OTHER_VERSION.get(f['guid']) if copy and how != 'identical' else None
            if not copy or (how != 'identical' and not reviewed):
                root, lic = licence(f['node'])
                live_only.append({'project': label, 'id': row['id'], 'url_r': url, 'file': f['name'],
                                  'osf_project': f'https://osf.io/{root}', 'licence': lic,
                                  'registered_copy': osf.file_link(copy) if copy else '', 'why': how})
                continue
            new = osf.file_link(copy)
            text = f"copy in registration osf.io/{copy['registration']} of {url}, " + (reviewed or 'the same file')
            if change:
                change['set']['url_r'] = new
                suffix = f' (linked as its {text})'
                change['note'] = change['note'][:500 - len(suffix)] + suffix
                line.update(new_url_r=new, note=change['note'])
            else:
                change = {'action': 'edit', 'id': row['id'], 'set': {'url_r': new},
                          'note': f"Link the archived copy of this study's report (fred-data#65): the {text}; "
                                  f"a registered copy cannot be changed or deleted"}
                changes.append(change)
                table.append({'project': label, 'id': row['id'], 'action': 'edit', 'doi_o': row['doi_o'],
                              'doi_r': row['doi_r'], 'old_url_r': row['url_r'], 'new_url_r': new,
                              'note': change['note']})
            print(f"  {row['id']}: {url} -> {new}")
    with OUT_LIVE.open('w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=['project', 'id', 'url_r', 'file', 'osf_project', 'licence',
                                               'registered_copy', 'why'])
        w.writeheader()
        w.writerows(live_only)
    print(f'{len(live_only)} report(s) only in a live OSF project -> {OUT_LIVE.name}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--no-run', action='store_true', help="merge the projects' last outputs only")
    args = ap.parse_args()
    if not args.no_run:
        for script in dict.fromkeys(s for _, s, _, _ in PROJECTS):
            print(f'running {script}')
            subprocess.run([sys.executable, '-I', str(HERE / script)], check=True, stdout=subprocess.DEVNULL)

    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        flora = {r['id']: r for r in csv.DictReader(f)}
    changes, table, problems = [], [], []
    for label, _, name, _ in PROJECTS:
        path = HERE / name
        if not path.exists():
            problems.append(f'{label}: {name} missing')
            continue
        for change in json.loads(path.read_text(encoding='utf-8')):
            record = flora.get(change['id'])
            text = change.get('note') or change.get('reason') or ''
            new = (change.get('set') or {}).get('url_r', '')
            if not record:
                problems.append(f"{change['id']}: not in flora.csv")
            if not 3 <= len(text) <= 500:
                problems.append(f"{change['id']}: note of {len(text)} characters")
            if new:
                why = link_answers(new)
                if why:
                    problems.append(f"{change['id']}: {new}: {why}")
            changes.append(change)
            table.append({'project': label, 'id': change['id'], 'action': change['action'],
                          'doi_o': record['doi_o'] if record else '', 'doi_r': record['doi_r'] if record else '',
                          'old_url_r': record['url_r'] if record else '', 'new_url_r': new,
                          'note': text})
    registered_pass(flora, changes, table)
    ids = [c['id'] for c in changes]
    problems += [f'{i}: changed more than once' for i in sorted({i for i in ids if ids.count(i) > 1})]
    if problems:
        print('NOT WRITTEN, fix first:\n  ' + '\n  '.join(problems))
        sys.exit(1)

    OUT_JSON.write_text(json.dumps(changes, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    for old in HERE.glob('flora_changes.part*.json'):
        old.unlink()
    parts = [changes[i:i + BATCH_MAX] for i in range(0, len(changes), BATCH_MAX)]
    for n, part in enumerate(parts, 1):
        (HERE / f'flora_changes.part{n}.json').write_text(
            json.dumps(part, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    counts = {}
    for row in table:
        key = (row['project'], row['action'])
        counts[key] = counts.get(key, 0) + 1
    for (label, action), n in counts.items():
        print(f'  {n:4}  {action:8} {label}')
    print(f'{len(changes)} changes -> {OUT_JSON.name}, {OUT_CSV.name}, {len(parts)} part file(s) of at most {BATCH_MAX}')


if __name__ == '__main__':
    main()
