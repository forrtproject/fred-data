#!/usr/bin/env python3
"""Link every Reproducibility Project: Psychology row in FLoRA to its study's final report.

FLoRA issue forrtproject/fred-data#65: rows of a many-study replication should link the
individual study's final report, not the meta-paper, a dataset or a project page. RP:P
(Open Science Collaboration 2015, doi:10.1126/science.aac4716) rows mostly link the OSF
registration of the study's project; a few link the report file itself.

For every RP:P row of output/flora.csv this script
  1. finds the study's live OSF project: from the row's url_r / alt_identifier_r (a
     registration -> the project it was registered from; a file -> its project) and,
     independently, from the master data file (osf.io/fgjvw, "Project URL"), matched on
     the original's journal, volume and first page;
  2. lists the project's OSF storage and components and picks the final report with the
     rules of flora-wikipedia's osc_rpp.pick_report (skip pre-data reports, proposals and
     materials; prefer files named final/report; then the latest);
  3. writes rpp_report_links.csv (one row per FLoRA row, with the file name as evidence
     and a status) and rpp_url_r_batch.json, the changes for
     flora-validation's scripts/flora_admin.py batch.

Rows are flagged, not guessed, when the project has no report, only a pre-data report,
several equally plausible final reports, or the two routes to the project disagree.
rpp_decisions.csv holds reviewed choices for flagged rows (FLoRA id, file guid, note);
they are applied on every run.

Rerun: python3 -I validation/many-study-reports/rpp_reports.py  (from the repo root).
OSF answers are cached under cache/ next to this script (gitignored); --refresh ignores
the cache. Standard library only.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FLORA = ROOT / 'output' / 'flora.csv'
CACHE = HERE / 'cache'
OUT_CSV = HERE / 'rpp_report_links.csv'
OUT_BATCH = HERE / 'rpp_url_r_batch.json'
DECISIONS = HERE / 'rpp_decisions.csv'

RPP_DOI = '10.1126/science.aac4716'
MASTER_URL = 'https://osf.io/download/fgjvw/'
API = 'https://api.osf.io/v2'
UA = {'User-Agent': 'fred-data-flora-report-links/1.0'}
REFRESH = False
GUID_RE = re.compile(r'osf\.io/([a-z0-9]{5})(?![a-z0-9])', re.I)


# ── OSF access, cached ────────────────────────────────────────────────────────

def get(url, binary=False):
    """GET with an on-disk cache; None for a private or missing page. Retries on throttling."""
    path = CACHE / 'http' / (hashlib.sha1(url.encode()).hexdigest() + ('.bin' if binary else '.json'))
    if path.exists() and not REFRESH:
        data = path.read_bytes()
        return None if data == b'__404__' else (data if binary else json.loads(data))
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(6):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
            break
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404, 410):   # private or gone
                path.write_bytes(b'__404__')
                return None
            if e.code in (429, 502, 503, 504) and attempt < 5:
                wait = int(e.headers.get('Retry-After') or 0) or 20 * (attempt + 1)
                print(f'  OSF {e.code}; waiting {wait}s', file=sys.stderr)
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == 5:
                raise
            time.sleep(10 * (attempt + 1))
    time.sleep(0.4)  # be polite to the anonymous API
    path.write_bytes(data)
    return data if binary else json.loads(data)


def listing(url):
    out = []
    while url:
        d = get(url)
        if d is None:
            return out
        out += d['data']
        url = d['links'].get('next')
    return out


def resolve_guid(guid):
    """What an OSF id is: ('nodes'|'registrations'|'files', data) or (None, None)."""
    d = get(f'{API}/guids/{guid.lower()}/?resolve=true')
    if not d:
        return None, None
    return d['data']['type'], d['data']


def live_project(guid):
    """The live project behind a node, registration or file id; None if unknown."""
    kind, d = resolve_guid(guid)
    if kind == 'nodes':
        # The node itself: its root can be the RP:P umbrella project (osf.io/ezum7),
        # which holds every study as a component.
        return d['id']
    if kind == 'registrations':
        src = ((d['relationships'].get('registered_from') or {}).get('data') or {}).get('id')
        return live_project(src) if src else None
    if kind == 'files':
        target = ((d['relationships'].get('target') or {}).get('data') or {}).get('id')
        return live_project(target) if target else None
    return None


def lineage(nid):
    """A node and the nodes above it, nearest first (a component's projects)."""
    out = []
    while nid and nid not in out:
        out.append(nid)
        kind, d = resolve_guid(nid)
        nid = ((d or {}).get('relationships', {}).get('parent', {}).get('data') or {}).get('id') \
            if kind == 'nodes' else None
    return out


def osf_files(nid, component=''):
    """All files in a node's OSF storage, recursing into folders and components."""
    out, todo = [], [f'{API}/nodes/{nid}/files/osfstorage/']
    while todo:
        for f in listing(todo.pop()):
            a = f['attributes']
            if a['kind'] == 'folder':
                rel = f['relationships']['files']
                todo.append((rel.get('links') or rel)['related']['href'])
            else:
                out.append(dict(name=a['name'], path=component + a['materialized_path'], node=nid,
                                id=f['id'], guid=a.get('guid'), modified=a.get('date_modified') or '',
                                created=a.get('date_created') or '', download=f['links'].get('download')))
    for c in listing(f'{API}/nodes/{nid}/children/'):
        out += osf_files(c['id'], f"{component}[{c['attributes']['title']}]")
    return out


# ── choosing the report (flora-wikipedia editing-support/osc_rpp.py) ──────────

PRE_DATA = re.compile(r'pre[- _]?data|pre[- _]?collection|proposal|draft|consent|stimul|debrief|instruction|questionnaire')
# Added here: original authors' comments on a report are not the report.
COMMENT = re.compile(r'comment|response|reply|review of')
MATERIALS = re.compile(r'\[(data|materials|study materials|measures|procedure|analysis audit)[^\]]*\]')


def score(f):
    """How likely a file is the team's final (post-data) report."""
    n, name = f['path'].lower(), f['name'].lower()
    if not re.search(r'\.(pdf|docx?|odt|rtf|html?)$', name):
        return -99
    s = 4 * ('report' in n) + 2 * ('final' in n) + ('replication' in name) \
        + any(w in name for w in ['revised', 'after review', 'post', 'results'])
    s -= 6 * bool(PRE_DATA.search(n))
    s -= 3 * bool(MATERIALS.search(n) and 'report' not in name)
    s -= 5 * bool(COMMENT.search(name))
    return s


def pick(files):
    """(chosen file or None, status, candidates shown as evidence)."""
    # Best score first; among equals the latest, and a PDF before its Word source.
    docs = sorted((f for f in files if score(f) >= 1),
                  key=lambda f: (score(f), f['modified'][:10], f['name'].lower().endswith('.pdf')), reverse=True)
    shown = '; '.join(f"{f['path']} [{score(f)}]" for f in docs[:4])
    if not docs:
        pre = [f for f in files if score(f) > -99 and 'report' in f['path'].lower()]
        if pre:
            return None, 'flag: pre-data report only', '; '.join(f['path'] for f in pre[:4])
        return None, 'flag: no report found', f'{len(files)} file(s) in storage'
    top = docs[0]
    stem = lambda f: f['name'].rsplit('.', 1)[0].lower()   # noqa: E731  report.docx = report.pdf
    rivals = [f for f in docs[1:] if score(f) == score(top) and stem(f) != stem(top)]
    if rivals:
        return top, 'flag: several plausible final reports', shown
    if score(top) < 4:
        return top, 'flag: weak match (no "report" in name or path)', shown
    return top, 'ok', shown


def file_guid(f):
    """The file's short id (its page is https://osf.io/<guid>); created if missing."""
    if f.get('guid'):
        return f['guid']
    d = get(f"{API}/files/{f['id']}/?create_guid=1")
    return (d or {}).get('data', {}).get('attributes', {}).get('guid')


# ── matching FLoRA rows to the master data ────────────────────────────────────

def first_page(pages):
    m = re.match(r'\s*[A-Za-z]?(\d+)', pages or '')
    return m[1] if m else ''


def journal_key(name):
    """FLoRA's journal name or the master data's abbreviation (JPSP, JEPLMC, PS)."""
    name = (name or '').strip().lower()
    if 'learning, memory' in name or name == 'jeplmc':
        return 'JEPLMC'
    if 'personality and social' in name or name == 'jpsp':
        return 'JPSP'
    if name in ('psychological science', 'ps', 'psci'):
        return 'PS'
    return name


def load_master():
    data = get(MASTER_URL, binary=True)
    rows = list(csv.DictReader(io.StringIO(data.decode('latin-1'))))
    for r in rows:
        r['_node'] = (GUID_RE.search(r['Project URL'] or '') or [None, None])[1]
        r['_key'] = (journal_key(r['Journal (O)']), r['Volume (O)'].strip(), first_page(r['Pages (O)']))
    return rows


def row_ids(row):
    """OSF ids named by a FLoRA row's url_r and alt_identifier_r, url_r first."""
    text = ' '.join([row['url_r'], row['alt_identifier_r']])
    return list(dict.fromkeys(m.lower() for m in GUID_RE.findall(text)))


def load_decisions():
    if not DECISIONS.exists():
        return {}
    with DECISIONS.open(newline='', encoding='utf-8') as f:
        return {r['id']: r for r in csv.DictReader(f)}


def main():
    global REFRESH
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--refresh', action='store_true', help='ignore the OSF cache')
    args = ap.parse_args()
    REFRESH = args.refresh

    with FLORA.open(newline='', encoding='utf-8-sig') as f:
        flora = [r for r in csv.DictReader(f) if r['doi_r'].strip().lower() == RPP_DOI]
    master = load_master()
    by_node = {}
    for r in master:
        by_node.setdefault(r['_node'], []).append(r)
    decisions = load_decisions()
    print(f'{len(flora)} RP:P rows in {FLORA.relative_to(ROOT)}; {len(master)} master-data rows')

    files_cache, out, batch = {}, [], []
    for row in flora:
        ids = row_ids(row)
        linked = list(dict.fromkeys(p for p in (live_project(i) for i in ids) if p))
        # A link into a component counts as its study's project when the master data
        # names a project above it (the RP:P umbrella osf.io/ezum7 is never one).
        linked = list(dict.fromkeys(next((a for a in lineage(n) if a in by_node), n) for n in linked))
        key = (journal_key(row['journal_o']), row['volume_o'].strip(), first_page(row['pages_o']))
        by_pages = [m for m in master if m['_key'] == key and m['_node']]
        nodes_pages = list(dict.fromkeys(m['_node'] for m in by_pages))
        note = []
        if linked and nodes_pages and not set(linked) & set(nodes_pages):
            status = 'flag: url_r project differs from the master data match'
            node = linked[0]
            note.append(f"master data by journal/volume/page gives {', '.join(nodes_pages)}")
        elif linked:
            node = next((n for n in linked if n in nodes_pages), linked[0])
            status = None
        elif len(nodes_pages) == 1:
            node, status = nodes_pages[0], None
            note.append('project from master data only')
        else:
            node = None
            status = 'flag: no OSF project found' if not nodes_pages else 'flag: several master-data projects'
        study = by_node.get(node, [])
        if node and not study:
            note.append('project not in master data')
        if any(m['Completion (R)'].strip() != '1' for m in study):
            note.append('master data: Completion (R) != 1')

        chosen, candidates, guid = None, '', None
        if node:
            if node not in files_cache:
                files_cache[node] = osf_files(node)
            chosen, pick_status, candidates = pick(files_cache[node])
            status = status or pick_status
            if chosen:
                guid = file_guid(chosen)
                if not guid:
                    status, note = 'flag: file has no OSF short id', note + ['no guid']

        decision = decisions.get(row['id'])
        if decision:
            guid = decision['guid'] or None
            if guid and not any(f.get('guid') == guid for f in files_cache.get(node, [])):
                # The reviewed report is in another project: the row linked the wrong study.
                node = next((a for a in lineage(live_project(guid)) if a in by_node), live_project(guid))
                files_cache.setdefault(node, osf_files(node))
                study = by_node.get(node, [])
            match = next((f for f in files_cache.get(node, []) if f.get('guid') == guid), None)
            chosen = match or (dict(path=decision.get('file', ''), name='') if guid else None)
            status = 'reviewed' if guid else 'reviewed: no report'
            note.append('decision: ' + decision['note'])

        proposed = f'https://osf.io/{guid}' if guid else ''
        current = row['url_r'].strip().rstrip('/')
        if proposed and status in ('ok', 'reviewed'):
            status = 'unchanged' if current.lower() == proposed.lower() else 'change'
        out.append({
            'id': row['id'], 'flora_id': row['flora_id'], 'doi_o': row['doi_o'],
            'original': f"{(json.loads(row['author_o'] or '[]') or [{}])[0].get('family', '')} ({row['year_o']})",
            'rpp_study': ', '.join(m['Study Num'] for m in study),
            'project': f'https://osf.io/{node}' if node else '',
            'current_url_r': row['url_r'], 'proposed_url_r': proposed,
            'report_file': chosen['path'] if chosen else '', 'status': status,
            'candidates': candidates, 'note': '; '.join(note)})
        if out[-1]['status'] == 'change':
            batch.append({'action': 'edit', 'id': row['id'], 'set': {'url_r': proposed},
                          'note': (f"Link this study's own final report (fred-data#65): file "
                                   f"\"{chosen['path'].lstrip('/')}\" in RP:P project osf.io/{node}"
                                   + (f" (master data osf.io/fgjvw, Study {out[-1]['rpp_study']})"
                                      if out[-1]['rpp_study'] else '')
                                   + f"; was {row['url_r']}")[:500]})
        print(f"{row['id']:14} {out[-1]['status'][:45]:45} {proposed:24} {out[-1]['report_file'][:70]}")

    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    OUT_BATCH.write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    counts = {}
    for r in out:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    print('\n'.join(f'  {n:3}  {s}' for s, n in sorted(counts.items(), key=lambda c: -c[1])))
    print(f'wrote {OUT_CSV.relative_to(ROOT)} and {OUT_BATCH.relative_to(ROOT)} ({len(batch)} changes)')


if __name__ == '__main__':
    main()
