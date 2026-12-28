"""TV Backlight 3 (H2A40) video settings that exist only as BLE frames.

The Govee app sets these over Bluetooth and the light reports them in the
``op.command`` frames of its status push; the Developer API has none of them.
Each was read from an H2A40's own reports while it was changed in the app, then
sent back through the ptReal passthrough and read again (2026-12-27):

    aa a9 10 0f <on>                    AI Filter
    aa a9 0b 01 <on>                    Black Bar Elimination
    aa a9 0a 06 <on> <mode> <secs> ..   Blank Screen (the rest is replayed)
    aa a9 06 01 <0-100>                 White balance
    aa ae 01 04 <left> <top> <right> <bottom>   Relative brightness, percent
    aa 05 00 <speed> <style> <saturation> <sound effects> 02 <softness>

The last one is the video-mode frame: its settings ride along with the sync
mode, so they are kept in the coordinator's video settings and sent with it.
The account (AWS IoT) login is required, as for the DreamView switch.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import PERCENTAGE

from .entity import GoveeEntity

if TYPE_CHECKING:
    from .coordinator import GoveeCoordinator
    from .models import GoveeDevice

TV_BACKLIGHT_SKUS: frozenset[str] = frozenset({"H2A40"})
# Bytes 5-18 of the video frame until the light reports its own.
DEFAULT_VIDEO_SETTINGS = bytes([0x64, 0x00, 0x02, 0x01]) + bytes(10)


@dataclass(frozen=True)
class FrameSetting:
    """One value inside a report frame.

    Attributes:
        key: Entity key, also the translation key suffix.
        prefix: Bytes 1-3 of the report that carries it; empty for a value of
            the video-mode frame.
        index: Byte of the 20-byte frame holding the value. For a video
            setting, the index into the settings bytes (frame bytes 5-18).
        kind: ``switch`` or ``number``.
        minimum: Lowest value of a number.
        replay: Send the rest of the last report along with the new value.
    """

    key: str
    prefix: tuple[int, ...]
    index: int
    kind: str
    minimum: int = 0
    replay: bool = False


FRAME_SETTINGS: tuple[FrameSetting, ...] = (
    FrameSetting("ai_filter", (0xA9, 0x10, 0x0F), 4, "switch"),
    FrameSetting("black_bar_elimination", (0xA9, 0x0B, 0x01), 4, "switch"),
    FrameSetting("blank_screen", (0xA9, 0x0A, 0x06), 4, "switch", replay=True),
    FrameSetting("white_balance", (0xA9, 0x06, 0x01), 4, "number"),
    FrameSetting("relative_brightness_left", (0xAE, 0x01, 0x04), 4, "number", replay=True),
    FrameSetting("relative_brightness_top", (0xAE, 0x01, 0x04), 5, "number", replay=True),
    FrameSetting("relative_brightness_right", (0xAE, 0x01, 0x04), 6, "number", replay=True),
    FrameSetting("relative_brightness_bottom", (0xAE, 0x01, 0x04), 7, "number", replay=True),
    FrameSetting("saturation", (), 0, "number"),
    FrameSetting("sound_effects", (), 1, "switch"),
    FrameSetting("sound_softness", (), 3, "number", minimum=1),
)
# Reports whose payload length is known, so a replayed frame stops there.
_REPLAY_LENGTHS: dict[tuple[int, ...], int] = {(0xA9, 0x0A, 0x06): 10, (0xAE, 0x01, 0x04): 8}


def is_tv_backlight(device: GoveeDevice) -> bool:
    """True for a model whose video settings this module knows."""
    return device.sku.upper() in TV_BACKLIGHT_SKUS and not device.is_group


def apply_report_frames(store: dict[tuple[int, ...], bytes], frames: list[bytes]) -> bool:
    """Keep the latest report of every known settings frame.

    Args:
        store: The device's reports by prefix; updated in place.
        frames: Decoded 20-byte frames of a status push.

    Returns:
        True if any kept report changed.
    """
    prefixes = {s.prefix for s in FRAME_SETTINGS if s.prefix}
    changed = False
    for frame in frames:
        if len(frame) != 20 or frame[0] != 0xAA:
            continue
        prefix = tuple(frame[1:4])
        if prefix in prefixes and store.get(prefix) != frame:
            store[prefix] = frame
            changed = True
    return changed


def build_setting_frame(setting: FrameSetting, last: bytes | None, value: int) -> bytes:
    """The ``33`` command that sets one report-frame value.

    Args:
        setting: A setting with a prefix (not a video-frame one).
        last: The light's last report of that frame, if any.
        value: The new byte.

    Returns:
        The command without padding or checksum.
    """
    length = _REPLAY_LENGTHS.get(setting.prefix, setting.index + 1) if setting.replay else setting.index + 1
    body = bytearray(last[:length]) if setting.replay and last is not None else bytearray(length)
    body[0] = 0x33
    body[1:4] = bytes(setting.prefix)
    body[setting.index] = value & 0xFF
    return bytes(body)


class _TvBacklightEntity(GoveeEntity):
    """One video setting of a TV backlight."""

    def __init__(self, coordinator: GoveeCoordinator, device: GoveeDevice, setting: FrameSetting) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, device)
        self._setting = setting
        self._attr_translation_key = f"tv_backlight_{setting.key}"
        self._attr_unique_id = f"{device.device_id}_tv_backlight_{setting.key}"

    def _value(self) -> int | None:
        setting = self._setting
        if not setting.prefix:
            return self.coordinator.tv_backlight_video_settings(self._device_id)[setting.index]
        report = self.coordinator.tv_backlight_reports(self._device_id).get(setting.prefix)
        return report[setting.index] if report is not None else None

    async def _set(self, value: int) -> None:
        if not await self.coordinator.async_set_tv_backlight_setting(self._device_id, self._setting, value):
            raise self._command_failed()
        self.async_write_ha_state()


class GoveeTvBacklightSwitch(_TvBacklightEntity, SwitchEntity):
    """An on/off video setting."""

    @property
    def is_on(self) -> bool | None:
        """Whether the setting is on, None until the light reported it."""
        value = self._value()
        return None if value is None else bool(value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the setting on."""
        await self._set(1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the setting off."""
        await self._set(0)


class GoveeTvBacklightNumber(_TvBacklightEntity, NumberEntity):
    """A percentage video setting."""

    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: GoveeCoordinator, device: GoveeDevice, setting: FrameSetting) -> None:
        """Initialize the number."""
        super().__init__(coordinator, device, setting)
        self._attr_native_min_value = setting.minimum

    @property
    def native_value(self) -> float | None:
        """The value, None until the light reported it."""
        return self._value()

    async def async_set_native_value(self, value: float) -> None:
        """Send the value."""
        await self._set(int(value))


def tv_backlight_switches(coordinator: GoveeCoordinator) -> list[SwitchEntity]:
    """The on/off video settings of every known TV backlight."""
    return [
        GoveeTvBacklightSwitch(coordinator, device, setting)
        for device in coordinator.devices.values()
        if is_tv_backlight(device)
        for setting in FRAME_SETTINGS
        if setting.kind == "switch"
    ]


def tv_backlight_numbers(coordinator: GoveeCoordinator) -> list[NumberEntity]:
    """The percentage video settings of every known TV backlight."""
    return [
        GoveeTvBacklightNumber(coordinator, device, setting)
        for device in coordinator.devices.values()
        if is_tv_backlight(device)
        for setting in FRAME_SETTINGS
        if setting.kind == "number"
    ]
