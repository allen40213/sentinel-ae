from sentinel_ae.cli import main


def test_cli_fixture_run_with_approval(tmp_path, capsys):
    rc = main(["--data-dir", str(tmp_path), "run", "--surface", "fixture-native",
               "--request", "Project=Apollo; Hours=8; submit", "--approve"])
    out = capsys.readouterr().out
    assert rc == 0 and "CONFIRMATION REQUIRED" in out and "[COMPLETED]" in out


def test_cli_decline_exits_nonzero(tmp_path, capsys):
    rc = main(["--data-dir", str(tmp_path), "run", "--surface", "fixture-native", "--request", "Project=A; submit"])
    assert rc == 2 and "Nothing was sent" in capsys.readouterr().out


def test_cli_capabilities_native(tmp_path, capsys):
    assert main(["--data-dir", str(tmp_path), "capabilities", "--surface", "native"]) == 0
    out = capsys.readouterr().out
    assert "local_inference" in out and "hosted_fallback" in out
