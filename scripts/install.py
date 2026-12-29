"""Detect the host and set up Talented Lab without activating a shell environment."""

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
LOGIN = {"codex": ("login",), "opencode": ("auth", "login"), "pi": ()}


def native_hints():
    home = Path.home()
    codex = Path(os.environ.get("CODEX_HOME") or home / ".codex")
    pi = Path(os.environ.get("PI_CODING_AGENT_DIR") or home / ".pi" / "agent")
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    return {
        "codex": (codex / "auth.json", ("OPENAI_API_KEY", "CODEX_API_KEY")),
        "opencode": (data / "opencode" / "auth.json", ("OPENCODE_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY")),
        "pi": (pi / "auth.json", ("OPENROUTER_API_KEY", "GROQ_API_KEY", "NVIDIA_API_KEY", "ANTHROPIC_API_KEY")),
    }


def inventory():
    binaries = {name: shutil.which(name) for name in ("git", "t3", *LOGIN)}
    print(f"Talented Lab | {platform.system()} {platform.machine()} | Python {platform.python_version()}")
    for name, binary in binaries.items():
        state = "disponible en PATH" if binary else "fuera de PATH"
        print(f"  {name}: {state}")
    if not binaries["t3"]:
        markers = [Path.home() / ".t3", Path("/Applications/T3 Code.app")]
        if os.environ.get("APPDATA"):
            markers.append(Path(os.environ["APPDATA"]) / "t3code-v2")
        if any(marker.is_dir() for marker in markers):
            print("  T3: se encontraron datos o una aplicación local. Verifica el servidor desde T3.")
    for name, (path, variables) in native_hints().items():
        if path.is_file() or any(os.environ.get(key) for key in variables):
            print(f"  {name}: hay indicios de credenciales nativas. Verifica la sesión en Settings → Providers.")
    print("  T3 puede usar binarios administrados o rutas propias. Su catálogo muestra qué instancias están disponibles.")
    return binaries


def environment_python():
    windows = os.name == "nt"
    executable = Path("Scripts/python.exe" if windows else "bin/python")
    other = Path("bin/python" if windows else "Scripts/python.exe")
    folder = ROOT / ".venv"
    if (folder / other).exists() and not (folder / executable).is_file():
        folder = ROOT / f".venv-{platform.system().lower()}"
    python = folder / executable
    if not python.is_file() or subprocess.run(
        [python, "-m", "pip", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False
    ).returncode != 0:
        try:
            subprocess.run([sys.executable, "-m", "venv", folder], check=True)
        except subprocess.CalledProcessError:
            if platform.system() == "Linux":
                print("Verifica venv y ensurepip. En Debian/Ubuntu instala python3-venv. "
                      "En Fedora usa el Python distribuido por Fedora.", file=sys.stderr)
            raise
    return python


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Show host and harness detection without changes.")
    mode.add_argument("--apply", action="store_true", help="Install without an interactive confirmation.")
    parser.add_argument("--connect", choices=LOGIN, action="append", default=[], help="Open native provider login.")
    parser.add_argument("--profile", help="Profile to check or configure. Defaults to the host's active profile.")
    parser.add_argument("--catalog", type=Path, help="JSON mapping of harnesses to model IDs observed in T3.")
    parser.add_argument("--model", action="append", default=[], metavar="HARNESS=ID",
                        help="Authorize this exact T3 model for --profile and use it as the default.")
    parser.add_argument("--skills-root", type=Path, help="Override the host launcher directory.")
    args = parser.parse_args()
    if args.check and (args.connect or args.model):
        parser.error("--check cannot be combined with login or model changes.")
    routes = [entry.partition("=") for entry in args.model]
    if routes and (not args.profile or not args.catalog or any(
        harness not in LOGIN or not separator or not model
        for harness, separator, model in routes
    )):
        parser.error("Use --model HARNESS=ID with --profile and --catalog.")
    binaries = inventory()
    sys.stdout.flush()
    if args.check:
        return 0
    if sys.version_info < (3, 10) or not binaries["git"]:
        parser.exit(1, "Instala Git y Python 3.10 o posterior para continuar.\n")
    if not args.apply:
        if not sys.stdin.isatty():
            parser.error("Use --apply for noninteractive setup or --check for detection only.")
        if input("¿Preparar el entorno y registrar /talented-lab? [s/N] ").strip().lower() not in {"s", "si", "sí", "y", "yes"}:
            return 0
        if not args.connect:
            detected = [name for name in LOGIN if binaries[name]]
            if detected:
                choice = input(f"Inicio de sesión opcional ({', '.join(detected)}). Enter para conservar lo actual: ").strip()
                if choice and choice not in detected:
                    parser.error("Elige un harness detectado o ejecuta de nuevo sin iniciar sesión.")
                if choice:
                    args.connect.append(choice)
    try:
        for name in dict.fromkeys(args.connect):
            if not binaries[name]:
                print(f"{name} está fuera de PATH. Conecta la instancia desde T3 → Settings → Providers.")
                continue
            if name == "pi":
                print("En Pi escribe /login. Sal de Pi tras conectar los proveedores.", flush=True)
            subprocess.run([binaries[name], *LOGIN[name]], check=True)
        python = environment_python()
        subprocess.run([python, "-m", "pip", "install", "-r", ROOT / "requirements.txt"], check=True)
        workflow = ROOT / "scripts" / "workflow.py"
        subprocess.run([python, workflow, "validate-source"], check=True)
        subprocess.run([python, workflow, "migrate-settings", "--apply"], check=True)
        for harness, _, model in routes:
            subprocess.run([python, workflow, "remember-model", "--profile", args.profile,
                            "--harness", harness, "--model", model, "--visible-catalog",
                            args.catalog, "--confirm"], check=True)
        override = ["--skills-root", args.skills_root] if args.skills_root else []
        profile_args = ["--profile", args.profile] if args.profile else []
        subprocess.run([python, ROOT / "scripts" / "setup_t3.py", "--apply", *override, *profile_args], check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"La instalación se detuvo. Revisa el paso que falló y vuelve a ejecutar el asistente.\n{error}\n")
    print("En T3 actualiza Settings → Providers, abre un hilo y escribe /talented-lab seguido de tu solicitud.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
