#!/usr/bin/env python3
"""Link each Boyce et al. (2023) row in FLoRA to its student replication report.

Boyce, Mathur & Frank (2023), doi:10.1098/rsos.231240, pooled eleven years of Stanford
student replication projects. Their data file (github.com/vboyce/251-254-MA,
data/raw_data.csv) records for each project whether the student shared the report
(replication_report_included); shared reports are in the repository's reports/ folder.
Rows whose project shared no report are listed, not excluded: how FLoRA should treat
such entries is open (fred-data issue on Boyce entries without reports).

For every Boyce row of output/flora.csv:
  * no url_r: find the project in raw_data.csv (first author + year of the original);
    report shared -> link it; not shared -> list it as 'no report shared';
  * url_r is a saved RPubs page (the repository's reports/*.html and some OSF copies
    are RPubs wrappers whose report sits in a missing frame) -> link the RPubs page
    named inside it, after checking that page holds the report;
  * url_r is an RP:P project on OSF -> its final report, as rpp_reports.py picks it;
  * the report is on RPubs -> its Wayback Machine capture from rpubs_wayback.csv
    (archive_rpubs.py), as RPubs is no durable home.
Writes boyce_report_links.csv and boyce_changes.json (flora_admin.py batch format).

Rerun: python3 -I validation/many-study-reports/boyce_reports.py  (repo root).
"""
import csv
import html
import io
import json
import re
import sys
import unicodedata
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rpp_reports as osf  # noqa: E402  (shared, cached HTTP and OSF access)

DOI_R = '10.1098/rsos.231240'
REPO = 'https://github.com/vboyce/251-254-MA'
RAW = 'https://raw.githubusercontent.com/vboyce/251-254-MA/main/'
TREE = 'https://api.github.com/repos/vboyce/251-254-MA/git/trees/main?recursive=1'
OUT_CSV = HERE / 'boyce_report_links.csv'
OUT_BATCH = HERE / 'boyce_changes.json'
WAYBACK = HERE / 'rpubs_wayback.csv'   # archive_rpubs.py
# Reviewed 2026-12-09 against Boyce's raw_data.csv and the RP:P master data (osf.io/fgjvw).
OVERRIDES = {
    'FLORA-001943': ('edit', 'https://osf.io/2pbaf',
                     'the Stanford project albarracin2008 (N = 88) is RP:P study 49 (Kim, N = 88); '
                     'osf.io/yt5q8 is a copy of its project osf.io/vy1bc, whose final report this is, '
                     'as on FLORA-001941'),
    'FLORA-001873': (None, '',
                     'raw_data.csv: blankenship2008 (N = 209) has replication_report_included = no; '
                     'the linked osf.io/v3e2z is the report of a different replication, RP:P study 72 '
                     '(Lemm, N = 251), which FLORA-001872 already holds'),
}
RPUBS = re.compile(r'https?://(?:www\.)?rpubs\.com/(?!auth/|users/|publish/)[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
STATIC = re.compile(r'(?:https?:)?//rstudio-pubs-static\.s3\.amazonaws\.com/[0-9]+_[0-9a-f]+\.html')


def plain(text):
    text = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z]', '', text.lower())


def page_text(raw):
    raw = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', raw, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', raw))).strip()


def fetch_text(url):
    data = osf.get(url, binary=True)
    return data.decode('utf-8', 'ignore') if data else ''


def wrapper_target(raw):
    """The RPubs page a saved RPubs wrapper names, or None if raw is a report itself."""
    text = page_text(raw)
    if len(text) > 3000 or not text.startswith('RPubs'):
        return None
    links = RPUBS.findall(raw)
    https = [u for u in links if u.startswith('https://')]
    return (https or links or [None])[0]


def rpubs_report(url):
    """(https url, text length, has results) of an RPubs page's report."""
    url = 'https://' + url.split('://', 1)[1]
    page = fetch_text(url)
    static = STATIC.search(page)
    if not static:
        return url, 0, False
    text = page_text(fetch_text('https:' + static[0] if static[0].startswith('//') else static[0]))
    low = text.lower()
    results = ('summary of replication attempt' in low or 'confirmatory analys' in low) and len(text) > 5000
    return url, len(text), results


def main():
    projects = list(csv.DictReader(io.StringIO(fetch_text(RAW + 'data/raw_data.csv'))))
    tree = json.loads(fetch_text(TREE))
    reports = {Path(t['path']).stem.lower(): t['path'] for t in tree['tree']
               if t['type'] == 'blob' and t['path'].startswith('reports/') and t['path'].count('/') == 1}
    with osf.FLORA.open(newline='', encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if r['doi_r'].strip().lower() == DOI_R]
    wayback = {}
    if WAYBACK.exists():
        with WAYBACK.open(newline='', encoding='utf-8') as f:
            wayback = {r['rpubs_url']: r['wayback_url'] for r in csv.DictReader(f) if r['wayback_url']}
    out, batch = [], []
    for row in rows:
        authors = json.loads(row['author_o'] or '[]')
        family = plain(authors[0].get('family')) if authors else ''
        current = row['url_r'].strip()
        action, proposed, evidence, status = None, '', '', 'unchanged'

        if current in ('', 'NA'):
            # The data file keys projects as <first author><year>; published and
            # online-first years differ by one, so the nearest year wins.
            same = [p for p in projects if plain(re.sub(r'\d.*', '', p['target_lastauthor_year'])) == family]
            year = int(row['year_o']) if row['year_o'].isdigit() else 0
            same.sort(key=lambda p: abs(int(re.search(r'\d{4}', p['target_lastauthor_year'])[0]) - year))
            best = same[0] if same and abs(int(re.search(r'\d{4}', same[0]['target_lastauthor_year'])[0]) - year) <= 1 else None
            if not best:
                status, evidence = 'flag: project not found in raw_data.csv', ''
            elif best['replication_report_included'] != 'yes':
                status = 'no report shared'
                evidence = (f"raw_data.csv: {best['target_lastauthor_year']} has "
                            f"replication_report_included = {best['replication_report_included']}")
            else:
                path = reports.get(best['target_lastauthor_year'].lower())
                if not path:
                    status, evidence = 'flag: report shared but not in reports/', best['target_lastauthor_year']
                else:
                    raw = fetch_text(RAW + urllib.parse.quote(path))
                    target = wrapper_target(raw) if path.endswith('.html') else None
                    proposed = rpubs_report(target)[0] if target else f'{REPO}/blob/main/{urllib.parse.quote(path)}'
                    action, status = 'edit', 'change'
                    evidence = f"raw_data.csv: {best['target_lastauthor_year']} report shared; {path}" + \
                               (f' is a saved copy of {proposed}' if target else '')
        else:
            gh = re.match(re.escape(REPO) + r'/blob/main/(reports/.+\.html)$', current)
            guid = re.fullmatch(r'https?://osf\.io/([a-z0-9]{5})/?', current, re.I)
            raw, where = None, ''
            if gh:
                raw, where = fetch_text(RAW + gh[1]), gh[1]
            elif guid:
                kind, data = osf.resolve_guid(guid[1])
                if kind == 'files' and data['attributes']['name'].lower().endswith('.html'):
                    raw, where = fetch_text(f'https://osf.io/download/{guid[1].lower()}/'), data['attributes']['name']
                elif kind == 'nodes':
                    chosen, pick_status, _ = osf.pick(osf.osf_files(guid[1].lower()))
                    if chosen and pick_status == 'ok':
                        proposed = f'https://osf.io/{osf.file_guid(chosen)}'
                        action, status = 'edit', 'change'
                        evidence = f"OSF project {guid[1]} ({data['attributes']['title'][:70]}): report {chosen['path']}"
                    else:
                        status = f'flag: OSF project, {pick_status}'
            target = wrapper_target(raw) if raw else None
            if target:
                url, length, ok = rpubs_report(target)
                if ok:
                    proposed, action, status = url, 'edit', 'change'
                    evidence = f'{where} is a saved RPubs page without the report; the report is at {url} ({length} chars, with results)'
                else:
                    status, evidence = 'flag: RPubs page has no results', url

        if row['id'] in OVERRIDES:
            action, proposed, evidence = OVERRIDES[row['id']]
            status = 'change' if action == 'edit' else 'flag: links another replication\'s report'
            evidence = 'reviewed: ' + evidence
        report = proposed or current
        if report in wayback:
            proposed, action, status = wayback[report], 'edit', 'change'
            evidence = (evidence + '; ' if evidence else '') + f'Wayback Machine copy of the RPubs report {report}'
        out.append({'id': row['id'], 'doi_o': row['doi_o'],
                    'original': f"{authors[0].get('family', '') if authors else ''} ({row['year_o']})",
                    'current_url_r': current, 'proposed_url_r': proposed, 'action': action or '',
                    'status': status, 'evidence': evidence})
        if action == 'edit':
            batch.append({'action': 'edit', 'id': row['id'], 'set': {'url_r': proposed},
                          'note': f"Link this student replication's own report (fred-data#65): {evidence}; was {current}"[:500]})
        print(f"{row['id']:14} {status:40} {proposed or evidence}"[:180])

    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    OUT_BATCH.write_text(json.dumps(batch, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    counts = {}
    for r in out:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    print(counts, f'-> {len(batch)} changes')


if __name__ == '__main__':
    main()
