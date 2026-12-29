"""Preview or register the explicit talented-lab launcher for Codex in T3."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def contents():
    source = ROOT / "skills" / "talented-lab"
    frontmatter = (source / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
    skill = (
        f"---{frontmatter}---\n\n# talented-lab\n\n"
        f"Read and follow the current canonical skill: `{(source / 'SKILL.md').as_posix()}`.\n\n"
        f"Use Python: `{Path(sys.executable).resolve().as_posix()}`\n\n"
        f"Runner: `{(ROOT / 'scripts/workflow.py').as_posix()}`\n\n"
        f"Operator guide: `{(ROOT / 'docs/operations/supervised-t3.md').as_posix()}`\n"
    )
    return {
        Path("SKILL.md"): skill.encode(),
        Path("agents/openai.yaml"): (source / "agents/openai.yaml").read_bytes(),
    }


def register(skills_root, apply):
    files = contents()
    target = skills_root / "talented-lab"
    if target.exists() or target.is_symlink():
        if target.is_symlink() or not all(
            (target / path).is_file() and not (target / path).is_symlink()
            and matches_launcher(path, (target / path).read_bytes(), content) for path, content in files.items()
        ):
            raise ValueError(f"Existing launcher differs. Review it before replacing: {target}")
        return target, "Already registered"
    if not apply:
        return target, "Would register"
    skills_root.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=".talented-lab-", dir=skills_root))
    try:
        for path, content in files.items():
            destination = temp / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        temp.rename(target)
    finally:
        if temp.exists():
            for path in files:
                (temp / path).unlink(missing_ok=True)
            agents = temp / "agents"
            if agents.exists():
                agents.rmdir()
            temp.rmdir()
    return target, "Registered"


def matches_launcher(path, installed, expected):
    if path == Path("SKILL.md") and installed.startswith(b"---"):
        parts = installed.split(b"---", 2)
        if len(parts) == 3:
            expected_header = expected.split(b"---", 2)[1]
            description = rb"^description: [^\r\n]+$"
            parts[1] = re.sub(description, b"description: launcher", parts[1], flags=re.MULTILINE)
            expected = expected.replace(expected_header, re.sub(
                description, b"description: launcher", expected_header, flags=re.MULTILINE
            ), 1)
            installed = b"---".join(parts)
    return installed == expected


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
    cli.add_argument("--skills-root", type=Path, default=home / "skills")
    cli.add_argument("--apply", action="store_true")
    cli.add_argument("--profile")
    args = cli.parse_args()
    try:
        target, result = register(args.skills_root.expanduser().resolve(), args.apply)
    except (OSError, ValueError) as error:
        cli.exit(1, f"{error}\n")
    print(f"{result}: {target}")
    if args.apply:
        profile_args = ["--profile", args.profile] if args.profile else []
        check = subprocess.run(
            [sys.executable, str(ROOT / "scripts/workflow.py"), "configuration", *profile_args],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        if check.returncode != 0:
            cli.exit(1, f"Launcher is registered. Could not check routing: {check.stderr.strip()}\n")
        missing = [item["harness"] for item in json.loads(check.stdout) if item["status"] != "configured"]
        print("\nConfiguración talented-lab")
        print("1. Verifica los proveedores y sus modelos disponibles en T3 → Settings → Providers.")
        print(f"2. Registra en {(ROOT / 'settings.local.json').as_posix()} los modelos aprobados del perfil activo.")
        if missing:
            print("   Pendiente para: " + ", ".join(missing) + ".")
        print("   Si autorizas varios modelos por harness, elige uno en defaults.")
        print("3. Abre un hilo Codex en T3 y selecciona /talented-lab. Verifica el catálogo allí antes de delegar.")


if __name__ == "__main__":
    main()
