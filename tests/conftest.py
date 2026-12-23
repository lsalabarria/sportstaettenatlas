"""Übersprungene Tests: auf dem eigenen Rechner in Ordnung (z. B. ohne Chromium), in der GitHub
Action ein Fehler – sonst ginge die Webseite online, ohne dass die Browser-Tests gelaufen sind."""

import os


def _in_der_action(config) -> list:
    """Die übersprungenen Tests, wenn der Lauf in der Action läuft (dort ist CI gesetzt)."""
    bericht = config.pluginmanager.get_plugin("terminalreporter")
    return bericht.stats.get("skipped", []) if bericht and os.environ.get("CI") else []


def pytest_sessionfinish(session, exitstatus):
    if exitstatus == 0 and _in_der_action(session.config):
        session.exitstatus = 1


def pytest_terminal_summary(terminalreporter, config):
    if uebersprungen := _in_der_action(config):
        terminalreporter.section("In der GitHub Action darf kein Test ausfallen", red=True)
        gruende = {
            str(r.longrepr[2] if isinstance(r.longrepr, tuple) else r.longrepr)
            for r in uebersprungen
        }
        for grund in sorted(gruende):
            terminalreporter.write_line(grund)
