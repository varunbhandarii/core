"""Test the Tessie sensor platform."""

from copy import deepcopy
from datetime import timedelta
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import async_fire_time_changed
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.tessie.coordinator import TESSIE_SYNC_INTERVAL
from homeassistant.components.tessie.helpers import charge_state_to_option
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import StateType

from .common import TEST_VEHICLE_STATE_ONLINE, assert_entities, setup_platform


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Charging", "charging"),
        ("charging", "charging"),
        (True, "charging"),
        (False, "stopped"),
        ("Unexpected", None),
    ],
)
def test_charge_state_to_option(value: StateType, expected: str | None) -> None:
    """Test charge state conversion for enum sensor values."""
    assert charge_state_to_option(value) == expected


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_sensors(
    hass: HomeAssistant,
    snapshot: SnapshotAssertion,
    entity_registry: er.EntityRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Tests that the sensor entities are correct."""

    freezer.move_to("2024-01-01 00:00:00+00:00")

    entry = await setup_platform(hass, [Platform.SENSOR])

    assert_entities(hass, entry.entry_id, entity_registry, snapshot)


async def test_time_to_full_charge_ignores_poll_drift(
    hass: HomeAssistant,
    mock_get_state: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test the time to full charge only changes when the estimate changes."""
    entity_id = "sensor.test_time_to_full_charge"
    freezer.move_to("2024-01-01 00:00:00+00:00")
    await setup_platform(hass, [Platform.SENSOR])

    async def poll() -> None:
        freezer.tick(timedelta(seconds=TESSIE_SYNC_INTERVAL))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    await poll()
    assert hass.states.get(entity_id).state == "2024-01-01T00:30:10+00:00"

    # The vehicle still reports 30 minutes on the next poll
    await poll()
    assert hass.states.get(entity_id).state == "2024-01-01T00:30:10+00:00"

    state = deepcopy(TEST_VEHICLE_STATE_ONLINE)
    state["charge_state"]["minutes_to_full_charge"] = 20
    mock_get_state.return_value = state
    await poll()
    assert hass.states.get(entity_id).state == "2024-01-01T00:20:30+00:00"
