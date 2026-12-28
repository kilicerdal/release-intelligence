import json
import subprocess

from scripts import doctor


def test_version_and_missing_program():
    assert doctor.version("git version 2.38.2 (Apple Git-157)") == (2, 38, 2)
    assert doctor.version("v24.0.0") == (24, 0, 0)
    assert doctor.version("not installed") == ()
    assert doctor.probe(["missing-ri-test-probe-001"], {}) == ""


def test_version_specific_browser_check(tmp_path):
    path = tmp_path / "firefox-1589"
    path.mkdir()
    text = f"  Install location:    {path}"
    assert not doctor.browser_installed(text, "firefox")
    (path / "INSTALLATION_COMPLETE").touch()
    assert doctor.browser_installed(text, "firefox")
    assert not doctor.browser_installed(text.replace("1589", "1579"), "firefox")
    assert not doctor.browser_installed(text, "webkit")


def test_failure_exit_and_machine_readable_output(monkeypatch, capsys):
    monkeypatch.setattr(doctor, "probe", lambda *a: "")
    assert doctor.main(["--json", "--full"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert not data["ready"] and data["profile"] == "full"
    assert any(c["name"] == "Maven" and c["next"] for c in data["checks"])
    assert doctor.main(["--check"]) == 1
    text = capsys.readouterr().out
    assert "needs attention" in text and "OK ·" not in text


def test_timeout_keeps_process_output_private(monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("local", 12, output="private")

    monkeypatch.setattr(doctor.subprocess, "run", timeout)
    assert doctor.probe(["unused"], {}) == ""


def test_install_uses_no_existing_project_caches(tmp_path, monkeypatch):
    from scripts.clean_install import clean_env

    monkeypatch.setenv("npm_config_cache", "existing")
    monkeypatch.setenv("PIP_INDEX_URL", "private")
    monkeypatch.setenv("HTTP_PROXY", "private")
    env = clean_env(tmp_path)
    assert env["HOME"] == str(tmp_path / "home")
    assert env["npm_config_cache"] == str(tmp_path / "home/npm")
    assert env["PIP_NO_CACHE_DIR"] == "1"
    assert "PIP_INDEX_URL" not in env and "HTTP_PROXY" not in env
