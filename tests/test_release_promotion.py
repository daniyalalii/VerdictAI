import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHA = "a" * 40
PREVIOUS = "b" * 40
REGISTRY = "ghcr.io/example/verdictai"

KUBECTL = r"""#!/bin/sh
set -eu
if [ "$1" = "-n" ]; then shift 2; fi
case "$1 $2" in
    "apply --dry-run=server")
        if grep -q '^kind: CronJob$' "$4"; then echo schedule-dry-run >> "$TEST_LOG"; fi
        ;;
    "apply -f")
        if grep -q '^kind: CronJob$' "$3"; then
            echo schedule-promoted >> "$TEST_LOG"
            cat "$3" > "$TEST_DIRECTORY/published-schedule.yaml"
        elif grep -q '^kind: Deployment$' "$3"; then
            echo candidate-applied >> "$TEST_LOG"
            touch "$TEST_DIRECTORY/applied"
        fi
        ;;
    "get secret") echo 'secret/verdictai-postgres' ;;
    "create configmap") printf 'kind: ConfigMap\n' ;;
    "kustomize k8s")
        printf 'kind: Deployment\nimage: verdictai/gateway:replace-with-sha\nname: verdict-rules\n'
        ;;
    "get cronjob")
        if [ "$TEST_RELEASE_MODE" != cold ]; then printf false; fi
        ;;
    "get deployment")
        case "$*" in
            *containers*)
                sha="$IMAGE_SHA"
                if [ -f "$TEST_DIRECTORY/restored" ]; then sha="$TEST_PREVIOUS"; fi
                printf '%s/gateway:%s' "$REGISTRY" "$sha"
                ;;
            *annotations*)
                if [ "$TEST_RELEASE_MODE" != cold ]; then printf '%s 7' "$3"; fi
                ;;
            *) if [ -f "$TEST_DIRECTORY/applied" ]; then printf 'deployment.apps/%s' "$3"; fi ;;
        esac
        ;;
    "rollout status") echo "ready $3" >> "$TEST_LOG" ;;
    "exec -i")
        cat > /dev/null
        if { [ "$TEST_RELEASE_MODE" = failed-smoke ] || [ "$TEST_RELEASE_MODE" = cold ]; } \
                && [ ! -f "$TEST_DIRECTORY/restored" ]; then
            echo smoke-failed >> "$TEST_LOG"
            exit 1
        fi
        echo smoke-passed >> "$TEST_LOG"
        ;;
    "rollout undo")
        echo "restored $3 $4" >> "$TEST_LOG"
        touch "$TEST_DIRECTORY/restored"
        ;;
    "create -f")
        echo evaluated >> "$TEST_LOG"
        grep 'image:' "$3" >> "$TEST_LOG"
        ;;
    "wait --for=condition=complete")
        if [ "$TEST_RELEASE_MODE" = failed-evaluation ] && [ ! -f "$TEST_DIRECTORY/restored" ]; then exit 1; fi
        ;;
    "describe job/"*) echo "recorded evaluation failure" ;;
    "scale deployment/"*) echo "stopped $2 $3" >> "$TEST_LOG" ;;
    logs\ job/*) printf '{"passed":true}\n' ;;
    *) printf 'Unexpected kubectl call: %s\n' "$*" >&2; exit 98 ;;
esac
"""


def shell_path() -> str:
    shell = shutil.which("sh")
    if shell:
        return shell
    git = shutil.which("git")
    if sys.platform == "win32" and git:
        bundled = Path(git).parents[1] / "usr" / "bin" / "sh.exe"
        if bundled.is_file():
            return str(bundled)
    pytest.skip("POSIX shell not installed")


@pytest.mark.parametrize("mode", ["success", "failed-smoke", "failed-evaluation", "cold"])
def test_ingestion_schedule_only_changes_after_successful_release(tmp_path, mode):
    commands = tmp_path / "commands"
    commands.mkdir()
    for name, content in {
        "kubectl": KUBECTL,
        "python3": '#!/bin/sh\nexec "$TEST_PYTHON" "$@"\n',
    }.items():
        launcher = commands / name
        launcher.write_text(content, encoding="utf-8", newline="\n")
        launcher.chmod(0o755)
    log = tmp_path / "events.log"
    shell = shell_path()
    path = os.pathsep.join([str(commands), str(Path(shell).parent), os.environ["PATH"]])
    env = {
        **os.environ, "PATH": path,
        "TEST_PYTHON": Path(sys.executable).as_posix(), "TEST_DIRECTORY": tmp_path.as_posix(),
        "TEST_LOG": log.as_posix(), "TEST_PREVIOUS": PREVIOUS, "TEST_RELEASE_MODE": mode,
        "IMAGE_SHA": SHA, "REGISTRY": REGISTRY,
    }
    result = subprocess.run(
        [shell, "scripts/deploy-test.sh"], cwd=ROOT, env=env,
        capture_output=True, text=True, timeout=25, check=False,
    )
    assert "Unexpected kubectl call" not in result.stderr, result.stderr
    assert log.is_file(), result.stderr
    events = log.read_text(encoding="utf-8").splitlines()
    assert "schedule-dry-run" in events
    if mode == "success":
        assert result.returncode == 0, result.stderr
        assert events.index("ready statefulset/postgres") < events.index("ready deployment/gateway")
        assert events.index("ready deployment/redis") < events.index("ready deployment/gateway")
        assert events.index("schedule-promoted") > events.index("evaluated") > events.index("smoke-passed")
        schedule = (tmp_path / "published-schedule.yaml").read_text(encoding="utf-8")
        assert "suspend: false" in schedule and f"image: {REGISTRY}/ingestion:{SHA}" in schedule
    elif mode in {"failed-smoke", "failed-evaluation"}:
        assert result.returncode == 1 and "schedule-promoted" not in events
        assert "restored deployment/gateway --to-revision=7" in events
        assert "smoke-passed" in events
        assert any(f"image: {REGISTRY}/evaluation:{PREVIOUS}" in entry for entry in events)
        if mode == "failed-evaluation":
            assert any(f"image: {REGISTRY}/evaluation:{SHA}" in entry for entry in events)
    else:
        assert result.returncode == 1 and "schedule-promoted" not in events
        assert "stopped deployment/gateway --replicas=0" in events
        assert "smoke-passed" not in events
