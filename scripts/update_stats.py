"""Generate profile cards from GitHub's GraphQL API using the workflow token."""
import html
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USER = "AryaLolusare2712"
QUERY = """query($login:String!, $after:String, $prs:String!, $issues:String!) {
  user(login:$login) {
    contributionsCollection { totalCommitContributions totalRepositoriesWithContributedCommits }
    repositories(first:100, after:$after, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC) {
      pageInfo { hasNextPage endCursor }
      nodes { stargazerCount languages(first:20, orderBy:{field:SIZE,direction:DESC}) {
        edges { size node { name color } }
      } }
    }
  }
  prs:search(query:$prs, type:ISSUE) { issueCount }
  issues:search(query:$issues, type:ISSUE) { issueCount }
}"""


def query(after=None):
    payload = json.dumps({"query": QUERY, "variables": {
        "login": USER, "after": after, "prs": f"author:{USER} type:pr",
        "issues": f"author:{USER} type:issue",
    }}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=payload, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Content-Type": "application/json", "User-Agent": "profile-stats-workflow",
    })
    with urllib.request.urlopen(req, timeout=60) as response:
        result = json.load(response)
    if result.get("errors") or not result.get("data", {}).get("user"):
        raise RuntimeError(f"GitHub API error: {result.get('errors', 'user unavailable')}")
    return result["data"]


def text(x, y, value, size=15, color="#38d8c0"):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-family="Arial,sans-serif">{html.escape(str(value))}</text>'


def frame(title, body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="460" height="210" viewBox="0 0 460 210">'
            '<rect width="460" height="210" rx="10" fill="#1a1b27"/>' +
            text(24, 32, title, 19, '#70a5fd') + body + '</svg>\n')


def stats_card(rows, pull_requests):
    icons = ['☆', '◇', '⑂', 'ⓘ', '▣']
    body = ''.join(text(24, 67 + i * 29, icons[i], 20, '#bb9af7') +
                   text(52, 67 + i * 29, label + ':', 13, '#38d8c0') +
                   text(266, 67 + i * 29, value, 13, '#c0caf5')
                   for i, (label, value) in enumerate(rows))
    body += ('<circle cx="381" cy="109" r="43" fill="none" stroke="#2b3954" stroke-width="6"/>'
             '<path d="M381 66 A43 43 0 0 1 423 99" fill="none" stroke="#70a5fd" stroke-width="6" stroke-linecap="round"/>' +
             f'<text x="381" y="108" text-anchor="middle" fill="#38d8c0" font-family="Arial,sans-serif" font-weight="bold" font-size="25">{pull_requests}</text>' +
             '<text x="381" y="128" text-anchor="middle" fill="#c0caf5" font-family="Arial,sans-serif" font-size="12">pull requests</text>')
    return frame("Arya Lolusare's GitHub Stats", body)


def languages_card(languages):
    total = sum(size for _, size, _ in languages)
    top = languages[:6]
    body = '<rect x="24" y="54" width="412" height="10" rx="5" fill="#2b3954"/>'
    offset = 24.0
    for _, size, color in top:
        width = 412 * size / total if total else 0
        body += f'<rect x="{offset:.2f}" y="54" width="{width:.2f}" height="10" fill="{color}"/>'
        offset += width
    for i, (name, size, color) in enumerate(top):
        x, y = (24 if i % 2 == 0 else 235), 98 + (i // 2) * 35
        body += f'<circle cx="{x + 5}" cy="{y - 4}" r="5" fill="{color}"/>'
        body += text(x + 17, y, f'{name} {100 * size / total:.1f}%', 12, '#c0caf5')
    return frame('Most Used Languages', body)


def main():
    data = query()
    first = data
    stars = 0
    languages = {}
    while True:
        repositories = data['user']['repositories']
        for repo in repositories['nodes']:
            stars += repo['stargazerCount']
            for edge in repo['languages']['edges']:
                name = edge['node']['name']
                color = edge['node']['color'] or '#8b949e'
                old_size, _ = languages.get(name, (0, color))
                languages[name] = (old_size + edge['size'], color)
        if not repositories['pageInfo']['hasNextPage']:
            break
        data = query(repositories['pageInfo']['endCursor'])
    contributions = first['user']['contributionsCollection']
    stats = [('Total stars earned', stars), ('Commits (last year)', contributions['totalCommitContributions']),
             ('Total pull requests', first['prs']['issueCount']), ('Total issues', first['issues']['issueCount']),
             ('Repos with commits (last year)', contributions['totalRepositoriesWithContributedCommits'])]
    top = sorted(((name, size, color) for name, (size, color) in languages.items()),
                 key=lambda item: item[1], reverse=True)
    output = Path('stats')
    output.mkdir(exist_ok=True)
    (output / 'github-stats.svg').write_text(stats_card(stats, first['prs']['issueCount']), encoding='utf-8')
    (output / 'top-languages.svg').write_text(languages_card(top), encoding='utf-8')
    print('Stats generated at', datetime.now(timezone.utc).isoformat())


if __name__ == '__main__':
    main()
