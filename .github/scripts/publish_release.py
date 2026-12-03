"""Synchronize generated files on main and publish the tested distribution."""

import argparse
import json
import os
import re
import subprocess


BUNDLES = ("dist/chord2mml.js", "dist/chord2mml.mjs")
GENERATED_PARSERS = ("src/chord2mml_chord2ast.cjs", "src/chord2mml_chord2ast.mjs")
MAIN = "refs/heads/main"
BOT_IDENTITY = (
    "-c", "user.name=github-actions[bot]",
    "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
)
TAG_MESSAGE = "Publish GitHub Release"


def run(*command):
    return subprocess.check_output(command, encoding="utf-8").strip()


def sync():
    for _ in range(3):
        run("git", "fetch", "origin", MAIN)
        run("git", "checkout", "--detach", "FETCH_HEAD")
        source = run("git", "rev-parse", "HEAD")

        subprocess.run(["npm", "ci"], check=True)
        subprocess.run(["npm", "run", "build"], check=True)
        subprocess.run(["npm", "test", "--", "--runInBand"], check=True)

        run("git", "add", "--", *BUNDLES, *GENERATED_PARSERS)
        changed = run("git", "diff", "--cached", "--name-only")
        if changed:
            run("git", *BOT_IDENTITY, "commit", "-m", "build: update generated distribution")
        commit = run("git", "rev-parse", "HEAD")

        # A regular push rejects concurrent changes to main. Rebuild from the new tip.
        try:
            if changed:
                run("git", "push", "origin", f"HEAD:{MAIN}")
            elif run("git", "ls-remote", "origin", MAIN).split()[0] != source:
                continue
        except subprocess.CalledProcessError:
            if run("git", "ls-remote", "origin", MAIN).split()[0] == source:
                raise
            continue

        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write(f"commit={commit}\n")
        print(f"Synchronized distribution on main at {commit}.")
        return

    raise RuntimeError("main changed during three build attempts")


def version(tag):
    match = re.fullmatch(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", tag)
    return tuple(map(int, match.groups())) if match else None


def publish():
    releases = {
        release["tag_name"]: release
        for page in json.loads(run("gh", "api", "--paginate", "--slurp",
                                   "repos/{owner}/{repo}/releases"))
        for release in page
    }
    tags = set(run("git", "tag", "--list").splitlines())
    version_tags = sorted(
        (tag for tag in tags | releases.keys() if version(tag) is not None),
        key=version,
    )
    previous = next(
        (tag for tag in reversed(version_tags)
         if tag in releases and not releases[tag]["draft"] and not releases[tag]["prerelease"]),
        None,
    )

    source = run("git", "rev-parse", "HEAD")
    if previous and not run("git", "diff", "--name-only", previous, source, "--", "dist/"):
        print(f"Distribution matches {previous}.")
        return

    newest = version_tags[-1] if version_tags else None
    retry = False
    if newest in tags and (newest not in releases or releases[newest]["draft"]):
        ref = f"refs/tags/{newest}"
        annotation = run("git", "for-each-ref", "--format=%(objecttype):%(subject)", ref)
        retry = annotation == f"tag:{TAG_MESSAGE}" and run("git", "rev-parse", f"{ref}^{{commit}}") == source

    if retry:
        tag = newest
    else:
        major, minor, patch = version(newest) if newest else (0, 0, 0)
        tag = f"v{major}.{minor}.{patch + 1}"
        run("git", *BOT_IDENTITY, "tag", "-a", tag, source, "-m", TAG_MESSAGE)
        run("git", "push", "origin", f"refs/tags/{tag}")

    if tag not in releases:
        command = ["gh", "release", "create", tag, "--verify-tag", "--draft",
                   "--title", tag, "--generate-notes"]
        if previous:
            command.extend(("--notes-start-tag", previous))
        run(*command)

    run("gh", "release", "upload", tag, *BUNDLES, "--clobber")
    print(run("gh", "release", "edit", tag, "--draft=false", "--latest", "--verify-tag"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["sync", "release"])
    args = parser.parse_args()
    {"sync": sync, "release": publish}[args.command]()
