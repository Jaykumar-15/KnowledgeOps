"""Checks that the backend layer packages exist and import (T-015)."""

import importlib

import pytest

LAYERS = ["app", "app.api", "app.services", "app.providers", "app.core"]


@pytest.mark.parametrize("module", LAYERS)
def test_layer_package_imports(module: str) -> None:
    assert importlib.import_module(module) is not None
