#!/usr/bin/env python3
"""Archive the Boyce et al. (2023) RPubs reports in the Wayback Machine.

RPubs pages are a frame around the report, an HTML file on
rstudio-pubs-static.s3.amazonaws.com. Neither is a durable home, and almost none were
in the Wayback Machine (checked 2026-12-09). For every RPubs link that
boyce_report_links.csv proposes or keeps, this script finds the report file, reuses a
Wayback capture of it if one exists, otherwise asks Save Page Now for one, and records
the capture in rpubs_wayback.csv (rpubs url, report file, capture url). boyce_reports.py
links the capture.

Run after boyce_reports.py; rerun boyce_reports.py afterwards. Rows already in
rpubs_wayback.csv are not archived again.
Rerun: python3 -I validation/many-study-reports/archive_rpubs.py  (repo root).
"""
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import boyce_reports as boyce  # noqa: E402
import rpp_reports as osf  # noqa: E402

OUT = HERE / 'rpubs_wayback.csv'
FIELDS = ['rpubs_url', 'report_file', 'wayback_url']


def report_file(url):
    """The rstudio-pubs-static file behind an RPubs page (or the url, if it is that file)."""
    if 'rstudio-pubs-static' in url:
        return 'https://' + url.split('://', 1)[1]
    page = boyce.fetch_text('https://' + url.split('://', 1)[1])
    m = boyce.STATIC.search(page)
    return ('https:' + m[0] if m[0].startswith('//') else m[0]) if m else None


def open_url(url, timeout=120):
    return urllib.request.urlopen(urllib.request.Request(url, headers=osf.UA), timeout=timeout)


def capture(url):
    """The newest 200 capture of url in the Wayback Machine, or None."""
    q = 'https://web.archive.org/cdx/search/cdx?' + urllib.parse.urlencode(
        {'url': url, 'output': 'json', 'filter': 'statuscode:200', 'limit': '-1'})
    for attempt in range(4):
        try:
            rows = json.loads(open_url(q, 60).read() or b'[]')
            return f'https://web.archive.org/web/{rows[1][1]}/{url}' if len(rows) > 1 else None
        except (urllib.error.URLError, TimeoutError, ValueError):
            time.sleep(10 * (attempt + 1))
    return None


def save(url):
    """Ask Save Page Now for a capture; the capture url, or None."""
    for attempt in range(3):
        try:
            resp = open_url('https://web.archive.org/save/' + url, 180)
            final = resp.geturl()
            if '/web/' in final:
                return final.replace('http://', 'https://', 1)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 520, 523):
                print(f'  save {e.code} for {url}', file=sys.stderr)
                return None
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(60 * (attempt + 1))
    return None


def main():
    done = {}
    if OUT.exists():
        with OUT.open(newline='', encoding='utf-8') as f:
            done = {r['rpubs_url']: r for r in csv.DictReader(f) if r['wayback_url']}
    with (HERE / 'boyce_report_links.csv').open(newline='', encoding='utf-8') as f:
        urls = list(dict.fromkeys(r['proposed_url_r'] or r['current_url_r'] for r in csv.DictReader(f)))
    urls = [u for u in urls if ('rpubs' in u.lower() or 'rstudio-pubs' in u.lower()) and 'web.archive.org' not in u]
    def write():   # every capture known, kept across runs
        with OUT.open('w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(sorted(done.values(), key=lambda r: r['rpubs_url']))

    rows = []
    for url in urls:
        if url in done:
            rows.append(done[url])
            continue
        report = report_file(url)
        wayback = capture(report) if report else None
        how = 'existing'
        if report and not wayback:
            wayback, how = save(report), 'saved'
            time.sleep(15)   # Save Page Now allows a few captures a minute
        rows.append({'rpubs_url': url, 'report_file': report or '', 'wayback_url': wayback or ''})
        if wayback:
            done[url] = rows[-1]
            write()
        print(f"{url:60} {how if wayback else 'FAILED':8} {wayback or ''}", flush=True)
    write()
    print(f"{sum(bool(r['wayback_url']) for r in rows)} of {len(rows)} RPubs reports have a Wayback capture")


if __name__ == '__main__':
    main()
