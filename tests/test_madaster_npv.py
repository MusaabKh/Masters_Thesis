"""Madaster NPV card reading (no browser): the loading placeholder "€0" is not taken for a result, and a
card without a stable value raises instead of giving the run a missing NPV."""

from __future__ import annotations

import pytest

from sim_framework.adapters.madaster import outputs


class FakeTab:
    """The Financial tab's <main> text, one entry per read (the last one repeats)."""

    def __init__(self, cards: list[str]):
        self.cards, self.i = cards, 0

    def goto(self, *a, **k): pass
    def wait_for_load_state(self, *a, **k): pass
    def wait_for_timeout(self, ms): self.i += 1
    def locator(self, sel): return self
    def count(self): return 1
    def inner_text(self): return self.cards[min(self.i, len(self.cards) - 1)]


def card(text: str) -> str:
    return f"Net Present Value (NPV)\nEnd of life\n{text}\n"


class FakeClient:
    def __init__(self, cards): self.tab = FakeTab(cards)


def test_placeholder_zero_then_value_gives_the_value() -> None:
    client = FakeClient([card("€0")] * 8 + [card("-€152K")])
    assert outputs.read_npv(client, "b") == -152_000


def test_a_stable_value_is_accepted_after_three_equal_reads() -> None:
    client = FakeClient([card("€1.2M")])
    assert outputs.read_npv(client, "b") == 1_200_000 and client.tab.i == outputs.NPV_STABLE_READS


def test_a_real_zero_is_accepted_only_after_it_stayed() -> None:
    client = FakeClient([card("€0")])
    assert outputs.read_npv(client, "b") == 0 and client.tab.i == outputs.NPV_ZERO_STABLE_READS


def test_no_card_raises() -> None:
    with pytest.raises(TimeoutError):
        outputs.read_npv(FakeClient(["Loading…"]), "b")
