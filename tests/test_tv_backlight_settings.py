"""H2A40 video settings carried in BLE frames (tv_backlight.py).

Frames are the ones an H2A40 reported while each setting was changed in the app.
"""

from __future__ import annotations

from custom_components.govee.tv_backlight import (
    DEFAULT_VIDEO_SETTINGS,
    FRAME_SETTINGS,
    apply_report_frames,
    build_setting_frame,
)

SETTINGS = {s.key: s for s in FRAME_SETTINGS}
REPORTS = [
    bytes.fromhex("aaa9100f00000000000000000000000000000000001c"[:40]),
    bytes.fromhex("aaa90b0101000000000000000000000000000008"),
    bytes.fromhex("aaa90a0601010a0058020000000000000000005f"),
    bytes.fromhex("aaa906013c000000000000000000000000000038"),
    bytes.fromhex("aaae0104401f4b3200000000000000000000000027"[:40]),
    bytes.fromhex("aa410200000000000000000000000000000000e9"),
]


class TestReports:
    def test_keeps_only_known_frames(self) -> None:
        store: dict[tuple[int, ...], bytes] = {}
        assert apply_report_frames(store, REPORTS) is True
        assert set(store) == {(0xA9, 0x10, 0x0F), (0xA9, 0x0B, 0x01), (0xA9, 0x0A, 0x06), (0xA9, 0x06, 0x01), (0xAE, 0x01, 0x04)}
        assert apply_report_frames(store, REPORTS) is False

    def test_values_read_from_their_bytes(self) -> None:
        store: dict[tuple[int, ...], bytes] = {}
        apply_report_frames(store, REPORTS)
        read = {k: store[s.prefix][s.index] for k, s in SETTINGS.items() if s.prefix}
        assert read == {
            "ai_filter": 0,
            "black_bar_elimination": 1,
            "blank_screen": 1,
            "white_balance": 60,
            "relative_brightness_left": 64,
            "relative_brightness_top": 31,
            "relative_brightness_right": 75,
            "relative_brightness_bottom": 50,
        }

    def test_video_settings_sit_in_the_video_frame(self) -> None:
        # aa 05 00 01 0a | 64 01 02 50: saturation 100, sound effects on, softness 80
        settings = bytes.fromhex("64010250")
        assert settings[SETTINGS["saturation"].index] == 100
        assert settings[SETTINGS["sound_effects"].index] == 1
        assert settings[SETTINGS["sound_softness"].index] == 80
        assert DEFAULT_VIDEO_SETTINGS[:4] == bytes.fromhex("64000201")


class TestCommands:
    def test_plain_setting_sends_prefix_and_value(self) -> None:
        assert build_setting_frame(SETTINGS["black_bar_elimination"], None, 1) == bytes.fromhex("33a90b0101")
        assert build_setting_frame(SETTINGS["white_balance"], REPORTS[3], 50) == bytes.fromhex("33a9060132")
        # The AI Filter report ends in a timestamp, which is not sent back.
        assert build_setting_frame(SETTINGS["ai_filter"], REPORTS[0], 1) == bytes.fromhex("33a9100f01")

    def test_blank_screen_replays_its_mode_and_duration(self) -> None:
        assert build_setting_frame(SETTINGS["blank_screen"], REPORTS[2], 0) == bytes.fromhex("33a90a0600010a005802")

    def test_one_side_keeps_the_other_three(self) -> None:
        assert build_setting_frame(SETTINGS["relative_brightness_right"], REPORTS[4], 50) == bytes.fromhex("33ae0104401f3232")
