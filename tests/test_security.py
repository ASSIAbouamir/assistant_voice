import json

import pytest

from core import security


@pytest.mark.parametrize("has_crypto", [True, False])
def test_json_is_encrypted_then_read_back(tmp_path, monkeypatch, has_crypto):
    monkeypatch.setattr(security, "HAS_CRYPTO", has_crypto)
    engine = security.SecurityEngine(key_path=str(tmp_path / "guardian.key"))
    target = tmp_path / "profile.json"

    engine.write_secure_json(str(target), {"city": "Safi"})

    assert "Safi" not in target.read_text()
    assert engine.read_secure_json(str(target)) == {"city": "Safi"}


def test_each_installation_gets_its_own_key_without_cryptography(tmp_path, monkeypatch):
    monkeypatch.setattr(security, "HAS_CRYPTO", False)
    first = security.SecurityEngine(key_path=str(tmp_path / "a.key"))
    second = security.SecurityEngine(key_path=str(tmp_path / "b.key"))
    assert first.key != second.key


def test_unencrypted_files_are_still_readable(tmp_path):
    target = tmp_path / "old.json"
    target.write_text(json.dumps({"a": 1}))
    engine = security.SecurityEngine(key_path=str(tmp_path / "guardian.key"))
    assert engine.read_secure_json(str(target)) == {"a": 1}
