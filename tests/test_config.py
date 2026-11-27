import re

import pytest

from hif import config
from hif.services import REGISTRY

ALL_VARS = [v.name for spec in config.SPECS.values() for v in spec.vars]


@pytest.fixture
def no_keys(monkeypatch):
    for name in ALL_VARS:
        monkeypatch.delenv(name, raising=False)


def test_env_example_lists_every_var():
    text = (config.ROOT / ".env.example").read_text()
    listed = set(re.findall(r"^([A-Z0-9_]+)=", text, flags=re.M))
    assert listed == set(ALL_VARS)


def test_registry_matches_specs():
    assert list(REGISTRY) == list(config.SPECS)


def test_missing_and_get(no_keys, monkeypatch):
    assert config.missing("croma") == ["CROMA_API_KEY"]
    with pytest.raises(config.MissingKey):
        config.get("croma")
    monkeypatch.setenv("CROMA_API_KEY", "croma_live_abcdefghijk")
    creds = config.get("croma")
    assert creds["CROMA_API_KEY"] == "croma_live_abcdefghijk"
    assert "abcdefghijk" not in repr(creds)


def test_defaults_and_optional_vars(no_keys, monkeypatch):
    assert config.value("PAYKU_ENV") == "sandbox"
    monkeypatch.setenv("PAYKU_PUBLIC_TOKEN", "pub")
    assert config.missing("payku") == []  # el token privado es opcional
    assert config.missing("claude") == []  # el SDK puede usar un perfil de `ant auth login`
