#!/usr/bin/env python3
"""Copy the openly licensed live-only reports into a registered OSF project.

A registered file cannot be changed or deleted, while a live OSF project can be edited,
made private or deleted by its owners. Reports that sit in a live project and in none of
its registrations (osf_live_only.csv) can be copied into a registration of
our own when their licence allows it: CC BY 4.0 or CC0. This script

  1. creates (once) a draft registration without a project under the OSF_TOKEN
     account, licensed CC BY 4.0 (OSF no longer lets anyone create projects),
  2. uploads each report unchanged into a folder named after its source component and
     checks the uploaded SHA-256 against the source file,
  3. uploads ATTRIBUTION.csv (source, authors, licence, hash per file) and README.md,
  4. with --register, registers it (Open-Ended Registration, public once approved).

State is kept in forrt_archive.json, so a rerun resumes and never uploads or
registers twice. build_changes.py then links each report's registered copy.

Rerun: python3 -I validation/many-study-reports/archive_open_reports.py  (repo root,
OSF_TOKEN in the environment). Add --register to register once uploads are complete.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402  (cached HTTP)
import build_changes as build  # noqa: E402

API = 'https://api.osf.io/v2'
FILES = 'https://files.osf.io/v1/resources'
STATE = HERE / 'forrt_archive.json'
OPEN = {'CC-By Attribution 4.0 International', 'CC0 1.0 Universal'}
CC_BY = '563c1cf88c5e4a3877f9e96a'
OPEN_ENDED = '6afb9b928dd335a001daa56c'
RETROSPECTIVE = ('Analyses in this plan have been conducted already. At least some of the analyses described '
                 'in this analysis plan have been conducted by the authors making this a retrospective registration.')
SUBJECTS = ['584240da54be81056cecac48', '584240da54be81056cecac68', '584240da54be81056cecaab6']
TITLE = 'Archived replication reports for FLoRA'
DESCRIPTION = ('Unchanged copies of openly licensed replication reports that FLoRA, the FORRT Library of '
               'Replication Attempts (https://forrt.org/flora), links to. They are assembled here to give '
               'FLoRA a stable, timestamped link to each report. Each file keeps its source\'s licence and '
               'authors: see ATTRIBUTION.csv.')


class Conflict(Exception):
    """409: the file is already there (an upload that succeeded but answered an error)."""


def call(method, url, body=None, raw=None, ctype='application/vnd.api+json'):
    """One API call. OSF's file server sometimes answers 403 or 503 while its auth
    server is unreachable, so those are retried, as are 429 and 5xx."""
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    for attempt in range(6):
        req = urllib.request.Request(url, data=data, method=method, headers={
            'Authorization': 'Bearer ' + os.environ['OSF_TOKEN'], 'Content-Type': ctype})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                text = r.read()
            return json.loads(text) if text else None
        except urllib.error.HTTPError as e:
            if e.code == 409:
                raise Conflict(url) from None
            if e.code in (403, 429, 500, 502, 503, 504) and attempt < 5:
                time.sleep(30 * (attempt + 1))
                continue
            sys.exit(f'{method} {url}: {e.code} {e.read()[:500]!r}')
        except (urllib.error.URLError, TimeoutError):
            if attempt < 5:
                time.sleep(30 * (attempt + 1))
                continue
            raise


def save(state):
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


def sources():
    """The openly licensed live-only reports, with what attribution needs."""
    out = []
    for row in csv.DictReader((HERE / 'osf_live_only.csv').open(encoding='utf-8')):
        if row['licence'] not in OPEN:
            continue
        f = build.live_file(row['url_r'])
        node = osf.get(f"{API}/nodes/{f['node']}/")['data']['attributes']
        people = osf.get(f"{API}/nodes/{f['node']}/contributors/?filter[bibliographic]=true"
                         f"&page[size]=100&embed=users")['data']
        authors = '; '.join(c['embeds']['users']['data']['attributes']['full_name']
                            for c in people if 'data' in c['embeds']['users'])
        out.append(dict(row, component=f['node'], component_title=node['title'], authors=authors,
                        guid=f['guid'], sha256=f['sha256']))
    return out


def folder_name(s):
    return f"{s['project'].replace(':', '')} - osf.io {s['component']}"


def ensure_folder(state, name):
    if name in state['folders']:
        return state['folders'][name]
    d = call('PUT', f"{FILES}/{state['node']}/providers/osfstorage/?kind=folder&name={urllib.parse.quote(name)}")
    state['folders'][name] = d['data']['attributes']['path']
    save(state)
    return state['folders'][name]


def upload(state, folder_path, name, content, existing=None):
    """A new file in folder_path, or a new version of the file at existing."""
    q = urllib.parse.urlencode({'kind': 'file'} if existing else {'kind': 'file', 'name': name})
    try:
        d = call('PUT', f"{FILES}/{state['node']}/providers/osfstorage{existing or folder_path}?{q}", raw=content,
                 ctype='application/octet-stream')
    except Conflict:
        # Already uploaded by an attempt whose answer was lost: use that file (its
        # hash is checked by the caller).
        listing = call('GET', f"{FILES}/{state['node']}/providers/osfstorage{folder_path}")
        return next(f['attributes'] for f in listing['data'] if f['attributes']['name'] == name)
    return d['data']['attributes']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--register', action='store_true', help='register the project once all files are in')
    args = ap.parse_args()
    state = json.loads(STATE.read_text()) if STATE.exists() else {'folders': {}, 'files': {}}
    if 'draft' not in state:
        # OSF no longer creates projects, so the files go straight into a draft
        # registration without a project; its draft node holds them until registered.
        d = call('POST', f'{API}/draft_registrations/', {'data': {'type': 'draft_registrations',
            'relationships': {'registration_schema': {'data': {'type': 'registration-schemas', 'id': OPEN_ENDED}},
                              'provider': {'data': {'type': 'registration-providers', 'id': 'osf'}}}}})
        state['draft'] = d['data']['id']
        state['node'] = d['data']['relationships']['branched_from']['links']['related']['href'].rstrip('/').split('/')[-1]
        save(state)
    if not state.get('metadata'):
        call('PATCH', f"{API}/draft_registrations/{state['draft']}/", {'data': {
            'type': 'draft_registrations', 'id': state['draft'],
            'attributes': {'title': TITLE, 'description': DESCRIPTION, 'category': 'data',
                           # Open-Ended Registration v4: summary, and foreknowledge of data
                           # (an archive of finished reports is retrospective).
                           'registration_responses': {'432-2': DESCRIPTION, '432-4': RETROSPECTIVE},
                           'node_license': {'year': '2026', 'copyright_holders': [
                               'The authors of each report, listed in ATTRIBUTION.csv']}},
            'relationships': {'license': {'data': {'type': 'licenses', 'id': CC_BY}}}}})
        state['metadata'] = True
        save(state)
    if not state.get('subjects'):
        # Registering needs a subject: Social and Behavioral Sciences > Psychology > Social Psychology.
        call('PATCH', f"{API}/draft_registrations/{state['draft']}/relationships/subjects/",
             {'data': [{'type': 'subjects', 'id': i} for i in SUBJECTS]})
        state['subjects'] = True
        save(state)
    print(f"draft registration {state['draft']} (files in draft node {state['node']})")

    rows = sources()
    for s in rows:
        if s['guid'] in state['files']:
            continue
        content = osf.get(f"https://osf.io/download/{s['guid']}/", binary=True)
        sha = hashlib.sha256(content).hexdigest()
        if s['sha256'] and sha != s['sha256']:
            sys.exit(f"{s['url_r']}: download does not match the source hash")
        got = upload(state, ensure_folder(state, folder_name(s)), s['file'], content)
        uploaded = (got.get('extra') or {}).get('hashes', {}).get('sha256')
        if uploaded != sha:
            sys.exit(f"{s['url_r']}: uploaded copy does not match ({uploaded} != {sha})")
        state['files'][s['guid']] = {'path': got['materialized'], 'sha256': sha}
        save(state)
        print(f"  {s['id']}: {s['url_r']} -> {got['materialized']}")

    table = io.StringIO()
    w = csv.writer(table)
    w.writerow(['file', 'flora_id', 'project', 'source', 'source_component', 'authors', 'licence', 'sha256'])
    for s in rows:
        w.writerow([state['files'][s['guid']]['path'], s['id'], s['project'], s['url_r'],
                    f"https://osf.io/{s['component']} ({s['component_title']}; top-level project {s['osf_project']})",
                    s['authors'], s['licence'], state['files'][s['guid']]['sha256']])
    readme = (f"# {TITLE}\n\n{DESCRIPTION}\n\n"
              'The files are unchanged; each SHA-256 matches its source. Each folder is named after '
              'the OSF component the file came from. Licences: CC BY 4.0 (attribute the authors in '
              'ATTRIBUTION.csv and link the source) or CC0 (no conditions). FLORA-001876 sits in a '
              'component of the Reproducibility Project: Psychology, whose project licence is CC0.\n')
    for name, text in (('ATTRIBUTION.csv', table.getvalue()), ('README.md', readme)):
        if state.get(name, {}).get('sha256') != hashlib.sha256(text.encode()).hexdigest():
            got = upload(state, '/', name, text.encode(), existing=state.get(name, {}).get('id'))
            state[name] = {'id': got['path'], 'sha256': hashlib.sha256(text.encode()).hexdigest()}
            save(state)
    print(f"{len(state['files'])} of {len(rows)} reports in the project")

    if args.register and 'registration' not in state:
        if len(state['files']) != len(rows):
            sys.exit('not every report is uploaded yet')
        draft_id = state['draft']
        reg = call('POST', f'{API}/registrations/', {'data': {'type': 'registrations', 'attributes': {
            'draft_registration': draft_id, 'registration_choice': 'immediate'}}})
        state['registration'] = reg['data']['id']
        save(state)
    if 'registration' in state:
        print('registration https://osf.io/' + state['registration'])
        links(state, rows)


def registered_files(url):
    """Every file under a registration's storage folder, read with the token (a
    registration is private until approved)."""
    out = []
    while url:
        d = call('GET', url)
        for item in d['data']:
            a = item['attributes']
            if a['kind'] == 'folder':
                out += registered_files(item['relationships']['files']['links']['related']['href'])
            else:
                out.append(item)
        url = d['links'].get('next')
    return out


def links(state, rows):
    """archive_changes.json: relink each report to its registered copy (matched on
    SHA-256), for flora_admin.py batch."""
    reg = state['registration']
    copies = {((f['attributes'].get('extra') or {}).get('hashes') or {}).get('sha256'): f
              for f in registered_files(f'{API}/registrations/{reg}/files/osfstorage/')}
    batch = []
    for s in rows:
        f = copies.get(state['files'][s['guid']]['sha256'])
        if not f:
            sys.exit(f"{s['url_r']}: no copy in registration {reg}")
        guid = f['attributes'].get('guid') or call('GET', f"{API}/files/{f['id']}/?create_guid=1")['data']['attributes']['guid']
        batch.append({'action': 'edit', 'id': s['id'], 'set': {'url_r': f'https://osf.io/{guid}'},
                      'note': (f"Link the archived copy of this study's report (fred-data#65): an unchanged copy of "
                               f"{s['url_r']} ({s['licence']}, by {s['authors'] or 'its authors'}) in registration "
                               f"osf.io/{reg}, which gives a stable, timestamped copy: the source project ({s['osf_project']}) "
                               f"has no registered copy")[:500]})
    (HERE / 'archive_changes.json').write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{len(batch)} relinks -> archive_changes.json')


if __name__ == '__main__':
    main()
