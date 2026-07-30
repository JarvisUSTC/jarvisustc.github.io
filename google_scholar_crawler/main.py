import json
import os
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class ScholarStatsParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capture_stat = False
        self.stats = []

    def handle_starttag(self, tag, attrs):
        classes = dict(attrs).get('class', '').split()
        self.capture_stat = tag == 'td' and 'gsc_rsb_std' in classes

    def handle_endtag(self, tag):
        if tag == 'td':
            self.capture_stat = False

    def handle_data(self, data):
        value = data.strip()
        if self.capture_stat and value.isdigit():
            self.stats.append(int(value))


def fetch_citation_count(scholar_id):
    query = urlencode({'user': scholar_id, 'hl': 'en'})
    url = f'https://scholar.google.com/citations?{query}'
    request = Request(url, headers={
        'User-Agent': (
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0 Safari/537.36'
        )
    })

    with urlopen(request, timeout=30) as response:
        parser = ScholarStatsParser()
        parser.feed(response.read().decode('utf-8'))

    if not parser.stats:
        raise RuntimeError('Google Scholar response did not contain citation statistics')
    return parser.stats[0], url


last_error = None
for attempt in range(3):
    try:
        citedby, source_url = fetch_citation_count(os.environ['GOOGLE_SCHOLAR_ID'])
        break
    except Exception as error:
        last_error = error
        if attempt < 2:
            time.sleep(5 * (attempt + 1))
else:
    raise RuntimeError('Unable to fetch Google Scholar citation statistics') from last_error

author = {
    'citedby': citedby,
    'updated': datetime.now(timezone.utc).isoformat(),
    'source_url': source_url,
    'publications': {},
}

print(json.dumps(author, indent=2))
os.makedirs('results', exist_ok=True)
with open('results/gs_data.json', 'w') as outfile:
    json.dump(author, outfile, ensure_ascii=False)

shieldio_data = {
    'schemaVersion': 1,
    'label': 'citations',
    'message': str(author['citedby']),
}
with open('results/gs_data_shieldsio.json', 'w') as outfile:
    json.dump(shieldio_data, outfile, ensure_ascii=False)
