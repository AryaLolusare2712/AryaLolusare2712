"""Generate profile cards from GitHub's GraphQL API using the workflow token."""
import html
import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

USER = "AryaLolusare2712"
STREAK_URL = ("https://streak-stats.demolab.com?user=" + USER +
              "&theme=tokyonight&hide_border=true")
QUERY = """query($login:String!, $after:String, $prs:String!, $issues:String!) {
  user(login:$login) {
    followers { totalCount }
    contributionsCollection { totalCommitContributions totalPullRequestReviewContributions totalRepositoriesWithContributedCommits }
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


def calculate_rank(commits, prs, issues, reviews, stars, followers):
    # Based on github-readme-stats' public ranking formula. This is an estimate,
    # not a rank awarded by GitHub. Reviews are limited to the past year.
    # https://github.com/anuraghazra/github-readme-stats/blob/master/src/calculateRank.js
    exp = lambda value, median: 1 - 2 ** (-value / median)
    log = lambda value, median: value / (value + median)
    score = (2 * exp(commits, 250) + 3 * exp(prs, 50) + exp(issues, 25) +
             exp(reviews, 2) + 4 * log(stars, 50) + log(followers, 10)) / 12
    percentile = 100 * (1 - score)
    levels = [(1, 'S'), (12.5, 'A+'), (25, 'A'), (37.5, 'A-'), (50, 'B+'),
              (62.5, 'B'), (75, 'B-'), (87.5, 'C+'), (100, 'C')]
    return next(level for threshold, level in levels if percentile <= threshold), score


def stats_card(rows, rank, score):
    icons = ['☆', '◇', '⑂', 'ⓘ', '▣']
    body = ''.join(text(24, 67 + i * 29, icons[i], 20, '#bb9af7') +
                   text(52, 67 + i * 29, label + ':', 13, '#38d8c0') +
                   text(266, 67 + i * 29, value, 13, '#c0caf5')
                   for i, (label, value) in enumerate(rows))
    circumference = 2 * 3.141592653589793 * 43
    body += ('<circle cx="381" cy="109" r="43" fill="none" stroke="#2b3954" stroke-width="6"/>' +
             f'<circle cx="381" cy="109" r="43" fill="none" stroke="#70a5fd" stroke-width="6" stroke-linecap="round" transform="rotate(-90 381 109)" stroke-dasharray="{circumference * score:.2f} {circumference:.2f}"/>' +
             f'<text x="381" y="117" text-anchor="middle" fill="#38d8c0" font-family="Arial,sans-serif" font-weight="bold" font-size="25">{html.escape(rank)}</text>')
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


def update_streak(output):
    """Save a valid streak SVG; retain the previous card on service failure."""
    try:
        request = urllib.request.Request(STREAK_URL, headers={'User-Agent': 'profile-stats-workflow'})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read(1_000_001)
        if len(data) > 1_000_000 or ET.fromstring(data).tag != '{http://www.w3.org/2000/svg}svg':
            raise ValueError('Streak service did not return a valid SVG')
        (output / 'streak.svg').write_bytes(data)
        print('Streak card updated')
    except Exception as exc:
        print(f'Warning: streak card not updated: {exc}')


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
    rank, score = calculate_rank(contributions['totalCommitContributions'], first['prs']['issueCount'],
                                 first['issues']['issueCount'], contributions['totalPullRequestReviewContributions'],
                                 stars, first['user']['followers']['totalCount'])
    (output / 'github-stats.svg').write_text(stats_card(stats, rank, score), encoding='utf-8')
    (output / 'top-languages.svg').write_text(languages_card(top), encoding='utf-8')
    update_streak(output)
    print('Stats generated at', datetime.now(timezone.utc).isoformat())


if __name__ == '__main__':
    main()
