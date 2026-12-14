"""Link personal instructions and skills to this checkout and install their dependencies."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AGENTS = ("codex", "opencode", "claude")
# Only move known entry points. Preserve the complete directory in the profile.
RETIRED_SKILLS = {
    "code-design": {"315c6f551650c0ba26f026e42bac0c1d61c77947b2e5868004ef381bfbb4a497"},
    "workstyle-feedback": {
        "f2879b678df1e8cd5c16253e634c33dc94d36f09e8d26678a0610583aab48d5d",
        "b25bc41903223e76da0cb8320aab480008eca5cc9fbd15cb76f0a976cc43f115",
    },
}
WRAPPERS = ("personal-playwright", "personal-skill-creator")
SKILLS = WRAPPERS + ("mise", "code-quality", "code-architecture", "naming", "technical-writing")


# Public upstream trees. Use immutable revisions so installs are reproducible.
UPSTREAM = {
    "playwright-cli": (
        "https://github.com/microsoft/playwright-cli.git",
        "c872a33cec77fa03c28fa7c6d1ad99d15d04ce42",
        "skills/playwright-cli",
    ),
    "skill-creator": (
        "https://github.com/openai/codex.git",
        "a1afa122738382adabe2dd1ccfc510a70ed381f0",
        "codex-rs/skills/src/assets/samples/skill-creator",
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("agents", choices=AGENTS, nargs="+")
    parser.add_argument("--wrappers-only", action="store_true", help="Link only personal wrappers and install their bases")
    parser.add_argument("--replace", action="store_true", help="Replace conflicting local copies with links")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without downloading or writing files")
    try:
        run(parser.parse_args())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


def run(args):
    agents = list(dict.fromkeys(args.agents))
    links = plan_links(agents, args.wrappers_only, args.replace)
    obsolete = install_external(agents, args.dry_run)
    if "codex" in agents:
        configure_codex_wrappers(args.dry_run)
    for source, dest in links:
        print(f"Link {dest} -> {source}")
        if not args.dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
                ready = Path(stage) / "ready"
                ready.symlink_to(source, target_is_directory=source.is_dir())
                replace_entry(ready, dest)
    if not args.wrappers_only:
        for agent in agents:
            if agent in ("codex", "opencode"):
                retire_skills(agent_dir(agent), args.dry_run)
    if not args.dry_run:
        for path in obsolete:
            shutil.rmtree(path)


def plan_links(agents, wrappers_only, replace):
    names = WRAPPERS if wrappers_only else SKILLS
    paths = [Path("skills") / name for name in names]
    if not wrappers_only:
        paths.append(Path("AGENTS.md"))
    links = []
    for path in paths:
        source = checked_path(ROOT, path).resolve()
        is_instructions_file = path.name == "AGENTS.md"
        entry = source if is_instructions_file else source / "SKILL.md"
        if not entry.is_file() or entry.is_symlink():
            raise ValueError(f"Missing or invalid source: {entry}")
        for agent in agents:
            name = "CLAUDE.md" if is_instructions_file and agent == "claude" else path.name
            dest = checked_path(agent_dir(agent), path.parent) / name
            if dest.is_symlink():
                if dest.resolve() == source:
                    continue
                raise ValueError(f"Unexpected symlink: {dest}")
            if dest.exists():
                check_local_copy(source, dest, replace)
            links.append((source, dest))
    return links


def check_local_copy(source, dest, replace):
    resolved = dest.resolve()
    if resolved == source or resolved in source.parents or source in resolved.parents:
        raise ValueError(f"Destination overlaps the checkout: {dest}")
    if source.is_dir() and dest.is_dir():
        local = contents(dest)
        expected = contents(source)
        extra = local.keys() - expected.keys()
        if extra:
            raise ValueError(f"Move extra files out of the skill before installing: {dest / min(extra)}")
        matches = local == expected
    elif source.is_file() and dest.is_file():
        matches = source.read_bytes() == dest.read_bytes()
    else:
        raise ValueError(f"Unexpected file type: {dest}")
    if not matches and not replace:
        raise ValueError(f"Local changes at {dest}. Review before using --replace.")


def replace_entry(ready, dest):
    previous = ready.parent / "previous"
    if dest.exists():
        dest.rename(previous)
    try:
        ready.rename(dest)
    except OSError:
        if previous.exists():
            previous.rename(dest)
        raise


def fetch_skill(name, cache):
    url, revision, folder = UPSTREAM[name]
    checkout = cache / name
    checkout.mkdir()

    def git(*args):
        subprocess.run(["git", "-C", str(checkout), *args], check=True)

    git("init", "--quiet")
    git("remote", "add", "origin", url)
    git("sparse-checkout", "init", "--cone")
    git("sparse-checkout", "set", folder)
    git("fetch", "--quiet", "--depth=1", "--filter=blob:none", "origin", revision)
    git("checkout", "--quiet", "--detach", revision)
    source = checked_path(checkout, folder)
    if not (source / "SKILL.md").is_file() or any(p.is_symlink() for p in source.rglob("*")):
        raise ValueError(f"Invalid upstream skill: {name}")
    return source


def contents(directory):
    files = {}
    for path in directory.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError(f"Unexpected entry in skill directory: {path}")
        if path.is_file():
            files[path.relative_to(directory)] = (path.read_bytes(), path.stat().st_mode & 0o111)
    return files


def legacy_bases(agents, sources, dry_run):
    obsolete = []
    if "opencode" in agents:
        for name in UPSTREAM:
            path = checked_path(agent_dir("opencode"), f"skills/{name}")
            if path.exists():
                if not dry_run and (not path.is_dir() or contents(path) != contents(sources[name])):
                    raise ValueError(f"Review modified legacy base before migration: {path}")
                print(f"Retire {path} after installing wrappers")
                obsolete.append(path)
    return obsolete


def install_external(agents, dry_run):
    with tempfile.TemporaryDirectory() as cache:
        sources = {} if dry_run else {n: fetch_skill(n, Path(cache)) for n in UPSTREAM}
        obsolete = legacy_bases(agents, sources, dry_run)
        for name in UPSTREAM:
            for agent in agents:
                root = agent_dir(agent)
                folder = "skills" if agent == "codex" else "skill-bases"
                dest = checked_path(root, f"{folder}/{name}")
                if dry_run:
                    print(f"{agent}: synchronize {name} at {dest}")
                    continue
                source = sources[name]
                if dest.is_dir() and contents(dest) == contents(source):
                    print(f"{agent}: {name} matches pinned revision")
                    continue
                if dest.exists() and not dest.is_dir():
                    raise ValueError(f"Expected a skill directory: {dest}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
                    ready = Path(stage) / "ready"
                    shutil.copytree(source, ready)
                    replace_entry(ready, dest)
                print(f"{agent}: installed {name} at {dest}")
    return obsolete


def configure_codex_wrappers(dry_run):
    root = agent_dir("codex")
    config = checked_path(root, "config.toml")
    current = config.read_text() if config.exists() else ""
    additions = []
    for folder in ("playwright-cli", "skill-creator", ".system/skill-creator"):
        path = root / "skills" / folder / "SKILL.md"
        entry = f"[[skills.config]]\npath = {json.dumps(str(path), ensure_ascii=False)}\nenabled = false\n"
        if entry not in current:
            additions.append(entry)
    if additions:
        print(f"Disable standalone wrapper bases in {config}")
        if not dry_run:
            root.mkdir(parents=True, exist_ok=True)
            with config.open("a") as out:
                out.write("\n" + "\n".join(additions))


def agent_dir(agent):
    if agent == "codex":
        return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    if agent == "claude":
        return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "opencode"


def checked_path(root, name):
    path = root / name
    if path.resolve() != root.resolve() / name:
        raise ValueError(f"Symlink in managed path: {path}")
    return path


def retire_skills(root, dry_run):
    for name, known_versions in RETIRED_SKILLS.items():
        entry = checked_path(root, f"skills/{name}/SKILL.md")
        if not entry.is_file():
            continue
        backup = checked_path(root, f"retired-skills/{name}")
        if backup.exists() or hashlib.sha256(entry.read_bytes()).hexdigest() not in known_versions:
            print(f"Warning: {entry} remains active. Check for local edits or an existing backup at {backup}.")
            continue
        print(f"Move {entry.parent} to {backup}")
        if not dry_run:
            backup.parent.mkdir(parents=True, exist_ok=True)
            entry.parent.rename(backup)


if __name__ == "__main__":
    main()
