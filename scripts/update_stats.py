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


def card(title, rows):
    body = ''.join(text(24, 70 + i * 29, label, 14, '#bdd2f7') +
                   text(400, 70 + i * 29, value, 14) for i, (label, value) in enumerate(rows))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="460" height="240" viewBox="0 0 460 240">'
            '<rect width="460" height="240" rx="12" fill="#1a1b27"/>' +
            text(24, 34, title, 20, '#70a5fd') + body + '</svg>\n')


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
                languages[name] = languages.get(name, 0) + edge['size']
        if not repositories['pageInfo']['hasNextPage']:
            break
        data = query(repositories['pageInfo']['endCursor'])
    contributions = first['user']['contributionsCollection']
    stats = [('Total stars earned', stars), ('Commits (last year)', contributions['totalCommitContributions']),
             ('Total pull requests', first['prs']['issueCount']), ('Total issues', first['issues']['issueCount']),
             ('Repositories with commits (last year)', contributions['totalRepositoriesWithContributedCommits'])]
    total = sum(languages.values())
    top = sorted(languages.items(), key=lambda item: item[1], reverse=True)[:5]
    language_rows = [(name, f'{100 * size / total:.1f}%') for name, size in top] if total else [('No language data', '')]
    output = Path('stats')
    output.mkdir(exist_ok=True)
    (output / 'github-stats.svg').write_text(card("Arya Lolusare's GitHub Stats", stats), encoding='utf-8')
    (output / 'top-languages.svg').write_text(card('Most Used Languages', language_rows), encoding='utf-8')
    print('Stats generated at', datetime.now(timezone.utc).isoformat())


if __name__ == '__main__':
    main()
