"""Select the Git revision for a paper already in the Folio catalog."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess

from build import FILES, ROOT, inputs


def candidate(repo, catalog, slug, ref):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

    if Path(git("rev-parse", "--show-toplevel")).resolve() != repo.resolve():
        raise ValueError("Run in the manuscript repository, not a parent repository")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("Invalid paper ID")
    updated = copy.deepcopy(catalog)
    targets = [entry for entry in updated["papers"] if entry["id"] == slug]
    if len(targets) != 1:
        raise ValueError("Add one matching paper to catalog.json first")
    spec = targets[0]
    rev = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
    spec.update(revision=rev, blobs={
        name: git("rev-parse", "--verify", "--end-of-options", f"{rev}:papers/{slug}/{name}")
        for name in FILES
    })
    inputs(repo / "papers" / slug, spec)
    return updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper")
    parser.add_argument("--ref", default="HEAD", help="Commit or fetched branch, such as origin/main")
    parser.add_argument("--write", action="store_true", help="Update only this paper in catalog.json")
    opts = parser.parse_args()
    path = ROOT / "catalog.json"
    previous = json.loads(path.read_text())
    updated = candidate(ROOT.parent, previous, opts.paper, opts.ref)
    spec = next(p for p in updated["papers"] if p["id"] == opts.paper)
    print(opts.paper, spec["revision"])
    for name, sha in spec["blobs"].items():
        print(name, sha)
    if opts.write:
        path.write_text(json.dumps(updated, indent=2, ensure_ascii=False) + "\n")
        print("Updated", path)
    else:
        print("Preview only. Use --write to save this selection.")


if __name__ == "__main__":
    main()
