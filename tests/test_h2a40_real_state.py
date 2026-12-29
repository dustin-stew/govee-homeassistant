"""H2A40 TV Backlight 3: the Video and Music switches follow the light's own mode report.

The Video report is the one an H2A40 gave to a status query while in Video
mode; the Music report follows docs/h2a40-frame-map.md.
"""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.govee.api.ble_packet import build_packet
from custom_components.govee.models import GoveeCapability, GoveeDevice, GoveeDeviceState, RGBColor
from custom_components.govee.models.commands import ColorCommand
from tests.test_cov_coordinator_control import _POWER, _add, _ble_manager, _coordinator, _sent

DEV = "AA:BB:CC:DD:EE:FF:2A:40"
VIDEO = "aa050000086400020100000000000000000000c0"
# Music mode, Energic, sensitivity 50, auto colour.
MUSIC = bytes(build_packet([0xAA, 0x05, 0x13, 0x05, 0x32, 0x00, 0x00])).hex()
PLAIN_COLOUR = bytes(build_packet([0xAA, 0x05, 0x15, 0x01])).hex()
_MOVIE = GoveeCapability(
    type="devices.capabilities.movie_setting",
    instance="movieMode",
    parameters={"dataType": "ENUM", "options": [{"name": "Game", "value": 0}]},
)


def _backlight(coord: Any, *, video: bool | None = None, music: bool | None = None) -> GoveeDeviceState:
    device = GoveeDevice(
        device_id=DEV, sku="H2A40", name="TV Backlight 3", device_type="devices.types.light",
        capabilities=(_POWER, _MOVIE),
    )  # fmt: skip
    state = _add(coord, device)
    state.power_state = True
    state.dreamview_enabled = video
    state.music_mode_enabled = music
    if music:
        state.music_mode_value = 0
        state.music_mode_name = "Energic"
    return state


def _push(state_coord: Any, frame: str) -> None:
    state_coord._on_mqtt_state_update(DEV, {"onOff": 1, "_op_frames": [frame]})


class TestModeReport:
    def test_video_started_in_the_app_turns_the_video_switch_on(self) -> None:
        coord = _coordinator()
        state = _backlight(coord, video=False, music=True)
        _push(coord, VIDEO)
        assert state.dreamview_enabled is True
        assert state.music_mode_enabled is False
        assert state.music_mode_name is None

    def test_music_started_in_the_app_turns_the_music_switch_on(self) -> None:
        coord = _coordinator()
        state = _backlight(coord, video=True)
        _push(coord, MUSIC)
        assert state.dreamview_enabled is False
        assert state.music_mode_enabled is True

    def test_music_report_keeps_the_style_home_assistant_sent(self) -> None:
        coord = _coordinator()
        state = _backlight(coord, video=False, music=True)
        _push(coord, MUSIC)
        assert state.music_mode_enabled is True
        assert state.music_mode_name == "Energic"

    def test_a_plain_colour_turns_both_off(self) -> None:
        coord = _coordinator()
        state = _backlight(coord, video=True, music=True)
        _push(coord, PLAIN_COLOUR)
        assert state.dreamview_enabled is False
        assert state.music_mode_enabled is False

    def test_a_push_without_the_report_changes_nothing(self) -> None:
        coord = _coordinator()
        state = _backlight(coord, video=True)
        coord._on_mqtt_state_update(DEV, {"onOff": 1, "brightness": 20})
        assert state.dreamview_enabled is True
        assert state.music_mode_enabled is None

    def test_other_models_keep_their_music_state(self) -> None:
        coord = _coordinator()
        device = GoveeDevice(
            device_id=DEV, sku="H6199", name="Light", device_type="devices.types.light", capabilities=(_POWER,)
        )
        state = _add(coord, device)
        state.music_mode_enabled = True
        _push(coord, VIDEO)
        assert state.music_mode_enabled is True

    def test_decoder_reports_whether_music_changed(self) -> None:
        state = GoveeDeviceState.create_empty(DEV)
        assert state.update_music_from_frames([bytes.fromhex(MUSIC)]) is True
        assert state.update_music_from_frames([bytes.fromhex(MUSIC)]) is False
        assert state.update_music_from_frames([bytes.fromhex(VIDEO)]) is True
        assert state.update_music_from_frames([b"\xaa\x05\x13"]) is False


class TestVideoCommand:
    @pytest.mark.asyncio
    async def test_on_skips_the_toggle_govee_rejects_and_sends_the_video_frame(self) -> None:
        coord = _coordinator()
        state = _backlight(coord)
        coord._ble_manager = _ble_manager()

        assert await coord.async_send_dreamview(DEV, True) is True

        assert _sent(coord) == []
        coord._ble_manager.async_send_dreamview.assert_awaited_once_with(DEV, "H2A40", None, None)
        assert state.dreamview_enabled is True

    @pytest.mark.asyncio
    async def test_off_restores_the_last_colour(self) -> None:
        coord = _coordinator()
        state = _backlight(coord, video=True)
        state.last_color = RGBColor(61, 255, 1)
        coord._ble_manager = _ble_manager()

        assert await coord.async_send_dreamview(DEV, False) is True

        assert _sent(coord) == [ColorCommand(color=RGBColor(61, 255, 1))]
        assert state.dreamview_enabled is False
        coord._ble_manager.async_send_dreamview.assert_not_awaited()
