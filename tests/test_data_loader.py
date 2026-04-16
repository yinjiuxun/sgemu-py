"""Tests for data.data_loader using sgemu-py/bin XML files."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import data.data_loader as dl


def _reset_registries() -> None:
    dl.units.clear()
    dl.items.clear()
    dl.items_by_group.clear()
    dl.ranks.clear()
    dl.binds.clear()
    dl.shop_data = None


def test_load_units() -> None:
    _reset_registries()
    bin_path = Path(__file__).resolve().parents[1] / "bin"
    dl.load_units(bin_path / "sg_units.xml")
    assert "Shade" in dl.units
    assert dl.units["Shade"].health > 0


def test_load_items() -> None:
    _reset_registries()
    bin_path = Path(__file__).resolve().parents[1] / "bin"
    dl.load_items(bin_path / "sg_items.xml")
    assert len(dl.items) > 0


def test_load_ranks() -> None:
    _reset_registries()
    bin_path = Path(__file__).resolve().parents[1] / "bin"
    dl.load_ranks(bin_path / "sg_ranks.xml")
    assert len(dl.ranks) > 0


def test_load_shop() -> None:
    _reset_registries()
    bin_path = Path(__file__).resolve().parents[1] / "bin"
    dl.load_shop(bin_path / "sg_shop.xml")
    assert dl.shop_data is not None
    assert len(dl.shop_data.shop_units) > 0


def test_load_binds() -> None:
    _reset_registries()
    bin_path = Path(__file__).resolve().parents[1] / "bin"
    dl.load_binds(bin_path / "sg_binds.xml")
    assert len(dl.binds) > 0


def test_load_data_all() -> None:
    _reset_registries()
    bin_path = Path(__file__).resolve().parents[1] / "bin"
    dl.load_data(str(bin_path))
    assert len(dl.units) > 0
    assert len(dl.items) > 0
    assert len(dl.ranks) > 0
    assert dl.shop_data is not None and len(dl.shop_data.shop_units) > 0
    assert len(dl.binds) > 0
