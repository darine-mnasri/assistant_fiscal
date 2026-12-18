import importlib
from pathlib import Path

import pytest
import yaml


@pytest.mark.parametrize("module", [
    "yaml", "qdrant_client", "sentence_transformers",
    "transformers", "fastapi", "streamlit",
])
def test_imports(module):
    importlib.import_module(module)


def test_import_pymupdf():
    import pymupdf  # noqa: F401


def _config():
    with open("config/models.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_config_lisible():
    assert _config()["corpus"]["document_id"] == "code_irpp_is"


def test_config_generateur():
    gen = _config()["generator"]
    assert gen["provider"]
    assert gen["temperature"] == 0


def test_env_example_present():
    assert Path(".env.example").exists()