import re, hashlib, httpx
from ..config import ROOT, env, require, SIM, Offline

BASE = "https://api.github.com"
REPO = r"[A-Za-z0-9][\w-]{0,38}/[A-Za-z0-9_][\w.-]{0,99}"


def validate_repo(repo):
    require(
        re.fullmatch(REPO, repo, re.ASCII) and not repo.endswith(".git"),
        "Use a GitHub owner/repository.",
        422,
    )


def clean(s):
    return re.sub(
        r"(?i)(?:\b(?:key|secret|password|token|authorization|api[_-]?key)\b\s*[:=].*|-----BEGIN.*|[\w.+-]{1,80}@[\w.-]{1,128}\.\w+|(?:https?://)\S+|(?:gh[pousr]_|sk-|github_pat_)\S+|[a-z0-9_/+=-]{32,}|\+?\d[\d ()-]{8,}\d)",
        "[redacted]",
        s,
    )


def get(path):
    headers = {"Accept": "application/vnd.github+json"}
    if env("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + env("GITHUB_TOKEN")
    try:
        r = httpx.get(BASE + path, headers=headers, timeout=7, follow_redirects=False)
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError, ValueError):
        raise Offline(
            "GitHub is unavailable. Check the public PR and API rate limit."
        ) from None


def select(files, count):
    kept = {}
    skipped = []
    left = 24000
    for f in files:
        name = f["filename"]
        patch = f.get("patch", "")
        if (
            len(kept) >= 10
            or not patch
            or not left
            or clean(name) != name
            or re.search(
                r"(^|/)(\.|vendor/|dist/|build/|node_modules/)|lock|\.min\.|\.pem$|\.key$|credentials|secret|wallet\.dat",
                name,
                re.I,
            )
            or re.search(
                r"PRIVATE KEY|seed (?:phrase|words)|mnemonic|(?:api_key|password|access_token)\s*[:=]",
                patch,
                re.I,
            )
        ):
            skipped.append(clean(name))
            continue
        text = clean(patch)
        kept[name] = text[:left]
        if len(text) > left or (
            f.get("changes", 0)
            > len([x for x in patch.splitlines() if x.startswith(("+", "-"))])
        ):
            skipped.append(name + " (partial)")
        left -= len(kept[name])
    if count > len(files):
        skipped.append("Additional files omitted")
    return {"files": kept, "excluded": skipped}


def snapshot(repo, url, revision=1, metadata=False):
    validate_repo(repo)
    match = re.fullmatch(
        "https://github.com/" + re.escape(repo) + r"/pull/([1-9][0-9]{0,9})", url
    )
    require(match, "Choose a public pull request in this repository.", 422)
    if SIM:
        file = ROOT / "fixtures" / ("v" + str(min(revision, 2))) / "transfer.html"
        src = file.read_text()
        pair = (
            "fa991e3a" * 5,
            hashlib.sha1((src + str(revision)).encode()).hexdigest(),
        )
        return (
            pair
            if metadata
            else (*pair, select([{"filename": "transfer.html", "patch": src}], 1))
        )
    path = "/repos/" + repo + "/pulls/" + match[1]

    def read():
        p = get(path)
        base = p["base"]["repo"]
        require(
            base.get("private") is False and base["full_name"].lower() == repo.lower(),
            "Only public, matching pull requests are supported.",
            422,
        )
        pair = p["base"]["sha"], p["head"]["sha"]
        require(
            all(re.fullmatch("[0-9a-f]{40}", s) for s in pair),
            "Missing GitHub version.",
            503,
        )
        return pair, p["changed_files"]

    pair, n = read()
    if metadata:
        return pair
    files = []
    for page in range(1, 4):
        files += get(path + f"/files?per_page=30&page={page}")
        if len(files) >= n or len(select(files, n)["files"]) >= 10:
            break
    require(read() == (pair, n), "The PR changed while loading. Try again.")
    return (*pair, select(files, n))
