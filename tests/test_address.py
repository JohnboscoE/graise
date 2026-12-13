import pytest

from graise import graph


@pytest.fixture(autouse=True)
def local(monkeypatch, tmp_path):
    monkeypatch.setattr(graph, "load_env", lambda: None)
    monkeypatch.setattr(graph, "HOME", tmp_path)
    for name in ("HYDRADB_URL", "HYDRADB_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / "hydradb").mkdir()
    (tmp_path / "hydradb" / "auth-token").write_text("made-here\n")


def test_empty_settings_mean_the_local_node():
    assert graph.address() == ("bolt://127.0.0.1:7687", "made-here")


def test_your_own_hydradb(monkeypatch):
    monkeypatch.setenv("HYDRADB_URL", "bolt://example.test:7687")
    monkeypatch.setenv("HYDRADB_TOKEN", "yours")
    assert graph.address() == ("bolt://example.test:7687", "yours")


def test_the_local_token_is_never_sent_to_another_address(monkeypatch):
    monkeypatch.setenv("HYDRADB_URL", "bolt://example.test:7687")
    with pytest.raises(SystemExit, match="HYDRADB_TOKEN"):
        graph.address()
