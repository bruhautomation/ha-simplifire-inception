"""Instant updates from the cloud's long poll."""

from __future__ import annotations

import asyncio

import pytest
from aioresponses import CallbackResult
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.simplifire_inception import const
from custom_components.simplifire_inception.const import (
    CONF_PUSH,
    CONF_SERIAL,
    DOMAIN,
)
from custom_components.simplifire_inception.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import LONG_POLL_URL, POLL, POLL_URL, SERIAL, add_login


@pytest.fixture
def push_entry() -> MockConfigEntry:
    """A configured Inception with instant updates left at the default (on)."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Living Room",
        unique_id=SERIAL,
        data={
            "username": "user@example.com",
            "password": "secret",
            CONF_SERIAL: SERIAL,
        },
    )


class LongPoll:
    """A long poll the test answers by hand."""

    def __init__(self, mock_cloud) -> None:
        self.answers: asyncio.Queue[CallbackResult] = asyncio.Queue()
        self.etags: list[str | None] = []
        mock_cloud.get(LONG_POLL_URL, callback=self._answer, repeat=True)

    async def _answer(self, url, **kwargs) -> CallbackResult:
        self.etags.append((kwargs.get("headers") or {}).get("If-None-Match"))
        return await self.answers.get()

    def change(self, etag: str, **fields: str) -> None:
        self.answers.put_nowait(
            CallbackResult(payload={**POLL, **fields}, headers={"Etag": etag})
        )

    def answer(self, status: int) -> None:
        self.answers.put_nowait(CallbackResult(status=status))


async def settle(hass: HomeAssistant) -> None:
    for _ in range(5):
        await asyncio.sleep(0)
        await hass.async_block_till_done()


async def setup_push(hass, mock_cloud, entry) -> LongPoll:
    entry.add_to_hass(hass)
    add_login(mock_cloud)
    mock_cloud.get(POLL_URL, payload=POLL, repeat=True)
    long_poll = LongPoll(mock_cloud)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    return long_poll


async def test_change_shows_at_once(
    hass: HomeAssistant, mock_cloud, push_entry, monkeypatch
) -> None:
    # Answers here are instant, which would otherwise look like a broken
    # long poll after a few.
    monkeypatch.setattr(const, "PUSH_FAST_SECONDS", 0)
    long_poll = await setup_push(hass, mock_cloud, push_entry)
    assert hass.states.get("switch.living_room_heater").state == "off"

    long_poll.change("etag-1", height="1")
    await settle(hass)
    assert hass.states.get("switch.living_room_heater").state == "on"

    # "No change" keeps listening, and the last Etag is sent back each time.
    long_poll.answer(408)
    await settle(hass)
    long_poll.change("etag-2", height="0")
    await settle(hass)
    assert hass.states.get("switch.living_room_heater").state == "off"
    assert long_poll.etags[:3] == [None, "etag-1", "etag-1"]

    diag = await async_get_config_entry_diagnostics(hass, push_entry)
    assert diag["instant_updates"] == {"status": "listening", "updates_received": 2}
    assert [e["changes"] for e in diag["history"]] == [
        {"height": ["0", "1"]},
        {"height": ["1", "0"]},
    ]


async def test_failing_long_poll_leaves_polling_working(
    hass: HomeAssistant, mock_cloud, push_entry
) -> None:
    long_poll = await setup_push(hass, mock_cloud, push_entry)
    long_poll.answer(500)
    await settle(hass)
    coordinator = push_entry.runtime_data
    assert coordinator.push_status.startswith("retrying in 30 s")
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert hass.states.get("switch.living_room").state == "off"


async def test_long_poll_that_never_waits_is_paused(
    hass: HomeAssistant, mock_cloud, push_entry, monkeypatch
) -> None:
    monkeypatch.setattr(const, "PUSH_FAST_LIMIT", 1)
    long_poll = await setup_push(hass, mock_cloud, push_entry)
    long_poll.answer(408)
    await settle(hass)
    assert push_entry.runtime_data.push_status.startswith("paused for 600 s")
    assert len(long_poll.etags) == 1


async def test_turned_off_in_options(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    assert config_entry.options == {CONF_PUSH: False}
    long_poll = await setup_push(hass, mock_cloud, config_entry)
    assert long_poll.etags == []
    assert config_entry.runtime_data.push_status == "off"


async def test_answer_that_is_not_a_status_is_ignored(
    hass: HomeAssistant, mock_cloud, push_entry
) -> None:
    long_poll = await setup_push(hass, mock_cloud, push_entry)
    long_poll.answers.put_nowait(CallbackResult(payload={}))
    await settle(hass)
    coordinator = push_entry.runtime_data
    assert coordinator.push_updates == 0
    assert coordinator.push_status.startswith("retrying in 30 s")
    assert hass.states.get("sensor.living_room_room_temperature").state == "21.0"
