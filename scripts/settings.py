"""Load the host settings and adapt their policy to T3's runtime capabilities."""

import json

from contracts import ROOT, WorkflowError, load_yaml, validate

DEFAULTS = ROOT / "settings.json"
HOST = ROOT / "settings.local.json"
LEGACY = ROOT / "models" / "model-routing.yml"
LEGACY_HOST = ROOT / "models" / "model-routing.local.yml"
DEFAULT_PROFILE = "personal"


def settings(path):
    value = validate("settings", json.loads(path.read_text(encoding="utf-8-sig")))
    phases = {stage["phase"] for stage in value["pipeline"]}
    if len(phases) != len(value["pipeline"]) or any(
        next_phase not in phases for stage in value["pipeline"] for next_phase in stage.get("next", {}).values()
    ):
        raise WorkflowError("Pipeline phases must be unique and transitions must target a defined phase.")
    if any(role not in value["roles"] for phase in value["pipeline"] for role in phase["roles"]):
        raise WorkflowError("A pipeline phase references an undefined role.")
    if value.get("default_profile", DEFAULT_PROFILE) not in value["profiles"]:
        raise WorkflowError("The default profile must be declared in profiles.")
    return value


def merge_profiles(base, overrides):
    return {profile: {**base.get(profile, {}), **overrides.get(profile, {})}
            for profile in dict.fromkeys([*base, *overrides])}


def migrate():
    value = settings(DEFAULTS)
    if LEGACY_HOST.is_file() and LEGACY.is_file():
        legacy = load_yaml(LEGACY.read_text(encoding="utf-8"))
        for field in ("roles", "models"):
            value[field].update(legacy.get(field, {}))
        for field in ("profiles", "defaults"):
            value[field] = merge_profiles(value[field], legacy.get(field, {}))
    if LEGACY_HOST.is_file():
        remembered = load_yaml(LEGACY_HOST.read_text(encoding="utf-8"))
        for field in ("profiles", "defaults"):
            value[field] = merge_profiles(value[field], remembered.get(field, {}))
    return validate("settings", value)


def load_routing(config_path):
    catalog = settings(DEFAULTS)
    if config_path:
        config = settings(config_path) if config_path.suffix.lower() == ".json" else load_yaml(
            config_path.read_text(encoding="utf-8")
        )
    else:
        config = settings(HOST) if HOST.is_file() else (migrate() if LEGACY_HOST.is_file() else catalog)
    if config.get("version") != 1:
        raise WorkflowError("Unknown routing configuration version.")
    return catalog, config


def permissions(config, harness):
    mode = config.get("permissions", {}).get("mode", "auto")
    if mode == "supervised":
        runtime = "approval-required"
    elif mode == "auto":
        # Codex can inherit native Auto from T3; OpenCode and Pi cannot.
        runtime = "inherit" if harness == "codex" else "auto-accept-edits"
    else:
        raise WorkflowError("Permission mode must be auto or supervised.")
    return {
        "requestedMode": mode,
        "runtimeMode": runtime,
        "nativeCommandAuto": mode == "auto" and harness == "codex",
    }
