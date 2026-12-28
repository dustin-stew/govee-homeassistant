"""H2A40 TV Backlight 3 video modes: Vivid / Smooth / Solid x Movie / Game.

The reports are the ones an H2A40 gave while each mode was picked in the app.
"""

from __future__ import annotations

import pytest

from custom_components.govee.api.ble_packet import (
    DREAMVIEW_DEFAULT_SYNC_MODES,
    DREAMVIEW_SYNC_MODE_FRAMES,
    build_dreamview_packet,
    build_packet,
    parse_video_frame,
)

# mode -> the ``aa 05 00`` report captured for it
REPORTS = {
    "vivid_movie": "aa050000086400020100000000000000000000c0",
    "smooth_movie": "aa0500000a6400020100000000000000000000c2",
    "smooth_game": "aa0500010a6400020100000000000000000000c3",
    "solid_game": "aa050001096400020100000000000000000000c0",
    "solid_movie": "aa050000096400020100000000000000000000c1",
}


class TestH2A40VideoModes:
    def test_offers_all_six_modes(self) -> None:
        assert set(DREAMVIEW_SYNC_MODE_FRAMES["H2A40"]) == {
            "vivid_movie", "vivid_game", "smooth_movie", "smooth_game", "solid_movie", "solid_game",
        }  # fmt: skip
        assert DREAMVIEW_DEFAULT_SYNC_MODES["H2A40"] in DREAMVIEW_SYNC_MODE_FRAMES["H2A40"]

    @pytest.mark.parametrize(("mode", "report"), REPORTS.items())
    def test_report_reads_back_as_its_mode(self, mode: str, report: str) -> None:
        parsed = parse_video_frame("H2A40", bytes.fromhex(report))
        assert parsed is not None
        assert parsed[0] == mode

    @pytest.mark.parametrize(("mode", "report"), REPORTS.items())
    def test_command_mirrors_the_report(self, mode: str, report: str) -> None:
        command = build_dreamview_packet("H2A40", mode)
        assert command[0] == 0x33
        assert command[1:19] == bytes.fromhex(report)[1:19]

    def test_keeps_the_lights_own_settings(self) -> None:
        # Saturation 59% as reported after the app's slider was moved.
        parsed = parse_video_frame("H2A40", build_packet([0xAA, 0x05, 0x00, 0x01, 0x0A, 0x3B, 0x00, 0x02, 0x01]))
        assert parsed is not None
        command = build_dreamview_packet("H2A40", "vivid_movie", parsed[1])
        assert list(command[3:9]) == [0x00, 0x08, 0x3B, 0x00, 0x02, 0x01]

    def test_other_modes_are_not_video(self) -> None:
        assert parse_video_frame("H2A40", build_packet([0xAA, 0x05, 0x13, 0x03, 0x18])) is None
