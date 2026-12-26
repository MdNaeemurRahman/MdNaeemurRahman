"""Draw the two cards on the profile page from GitHub's own API.

Needs GITHUB_TOKEN and LOGIN. Standard library only. If anything fails the script
exits with an error and the old cards stay.
"""

import collections
import datetime
import html
import json
import os
import pathlib
import urllib.request

WIDTH = 400
BACKGROUND, BORDER, TITLE, TEXT, MUTED = "#0d1117", "#30363d", "#58a6ff", "#e6edf3", "#8b949e"


def graphql(query: str, **variables) -> dict:
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        answer = json.load(response)
    if answer.get("errors"):
        raise SystemExit(f"GitHub API error: {answer['errors']}")
    return answer["data"]["user"]


def collect(login: str) -> tuple[dict[str, int], list[tuple[str, str, int]]]:
    user = graphql(
        """query($login: String!) { user(login: $login) {
          contributionsCollection { contributionYears contributionCalendar { totalContributions } }
          pullRequests { totalCount }
          repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
            totalCount nodes { primaryLanguage { name color } } } } }""",
        login=login,
    )
    years = user["contributionsCollection"]["contributionYears"]
    # One request covers at most a year, so each year gets its own alias.
    per_year = " ".join(
        f'y{year}: contributionsCollection(from: "{year}-01-01T00:00:00Z",'
        f' to: "{year}-12-31T23:59:59Z") {{ contributionCalendar {{ totalContributions }} }}'
        for year in years
    )
    history = graphql(
        f"query($login: String!) {{ user(login: $login) {{ {per_year} }} }}", login=login
    )
    numbers = {
        "Contributions, last 12 months": user["contributionsCollection"]["contributionCalendar"][
            "totalContributions"
        ],
        f"Contributions since {min(years)}": sum(
            item["contributionCalendar"]["totalContributions"] for item in history.values()
        ),
        "Pull requests": user["pullRequests"]["totalCount"],
        "Public repositories": user["repositories"]["totalCount"],
    }
    counts: collections.Counter = collections.Counter()
    colours = {}
    for repository in user["repositories"]["nodes"]:
        language = repository["primaryLanguage"]
        if language:
            counts[language["name"]] += 1
            colours[language["name"]] = language["color"] or MUTED
    return numbers, [(name, colours[name], count) for name, count in counts.most_common(6)]


def card(title: str, body: str, footer: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="220"'
        f' viewBox="0 0 {WIDTH} 220" font-family="Segoe UI, Helvetica, Arial, sans-serif">'
        f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="219" rx="8"'
        f' fill="{BACKGROUND}" stroke="{BORDER}"/>'
        f'<text x="24" y="36" font-size="16" font-weight="600" fill="{TITLE}">{title}</text>'
        f"{body}"
        f'<text x="24" y="204" font-size="11" fill="{MUTED}">{footer}</text>'
        "</svg>\n"
    )


def activity_card(numbers: dict[str, int], today: str) -> str:
    rows = []
    for index, (label, value) in enumerate(numbers.items()):
        y = 74 + index * 30
        rows.append(
            f'<text x="24" y="{y}" font-size="14" fill="{TEXT}">{html.escape(label)}</text>'
            f'<text x="{WIDTH - 24}" y="{y}" font-size="14" font-weight="600" fill="{TEXT}"'
            f' text-anchor="end">{value:,}</text>'
        )
    return card("GitHub activity", "".join(rows), f"Updated {today}")


def language_card(languages: list[tuple[str, str, int]]) -> str:
    largest = max((count for _, _, count in languages), default=1)
    rows = []
    for index, (name, colour, count) in enumerate(languages):
        y = 64 + index * 22
        rows.append(
            f'<circle cx="29" cy="{y - 4}" r="5" fill="{colour}"/>'
            f'<text x="42" y="{y}" font-size="13" fill="{TEXT}">{html.escape(name)}</text>'
            f'<rect x="200" y="{y - 9}" width="{140 * count / largest:.0f}" height="9" rx="3"'
            f' fill="{colour}"/>'
            f'<text x="{WIDTH - 24}" y="{y}" font-size="13" fill="{MUTED}"'
            f' text-anchor="end">{count}</text>'
        )
    return card("Main languages", "".join(rows), "Number of my public repositories, forks left out")


def main() -> None:
    numbers, languages = collect(os.environ["LOGIN"])
    today = datetime.date.today().isoformat()
    folder = pathlib.Path(os.environ.get("OUTPUT", "assets"))
    folder.mkdir(exist_ok=True)
    (folder / "stats.svg").write_text(activity_card(numbers, today), encoding="utf-8")
    (folder / "languages.svg").write_text(language_card(languages), encoding="utf-8")
    print(numbers, [(name, count) for name, _, count in languages])


if __name__ == "__main__":
    main()
