# H2A40 (TV Backlight 3) frame map

Read from one H2A40 (firmware 1.00.17) on 2026-12-27 by changing each setting
in the Govee app and asking the light for its status, then sending the same
bytes back with `govee.send_raw_ptreal` (`33` in place of `aa`) and reading
again. "Set" says whether that round trip worked.

## Video mode: `aa 05 00 <speed> <style> <sat> <fx> 02 <soft>`

| Byte | Meaning | Values | Set |
|---|---|---|---|
| 3 | Speed | Movie `00`, Game `01` | yes |
| 4 | Style | Vivid `08`, Solid `09`, Smooth `0a` | yes |
| 5 | Saturation | 0-100 | yes |
| 6 | Sound effects | off `00`, on `01` | yes |
| 7 | not decoded | always `02` | |
| 8 | Sound effects softness | 1-100 | yes |

## Video settings with their own frame

| Frame | Meaning | Set |
|---|---|---|
| `aa a9 10 0f <on>` | AI Filter (the report ends in a date and time, not needed to set) | yes |
| `aa a9 0b 01 <on>` | Black Bar Elimination | yes |
| `aa a9 0a 06 <on> <mode> <seconds> 00 58 02` | Blank Screen; mode `01` is Low Brightness, the other mode and the last three bytes are not decoded | on/off |
| `aa a9 06 01 <0-100>` | White balance | yes |
| `aa ae 01 04 <left> <top> <right> <bottom>` | Relative brightness, percent | yes |

Seen but not decoded: `aa a9 02 01 32`, `aa a9 0f 04 00`, `aa 41 02`,
`aa 11 ...`, `aa 12 ...`, `aa 23 ...`.

## Music mode: `aa 05 13 <style> <sensitivity> <option> <manual colour> <r> <g> <b>`

| Style | Byte 3 | Option byte | Whole frame settable |
|---|---|---|---|
| Rhythm | `03` | Effect type: Dynamic `00`, Calm `01` | yes |
| Spectrum | `04` | none | yes (not tried beyond style) |
| Energic | `05` | none in the app | |
| Rolling | `06` | none | |
| Sprouting (Bloom in the app) | `30` | | style and sensitivity only |
| Shiny | `31` | | style and sensitivity only |
| Separation | `32` | Separation point as reported after an app change | style and sensitivity only |
| Hopping | `33` | | style and sensitivity only |
| Piano Keys | `34` | | style and sensitivity only |
| Fountain | `35` | | style and sensitivity only |
| Day and Night | `37` | | style and sensitivity only |

Byte 6 is `00` for Auto colour and `01` for the single colour in bytes 7-9.

For the `3x` styles the option, colour flag and colour sent in this frame are
ignored, and the report can keep the previous style's values. Their Gradient,
colour palette, Number of keys / segments, Speed, Direction and Background
colour are not in any status frame: turning Gradient on in the app changed no
reported frame. The app must send them another way, which a status read cannot
show.

The light does not push any of this when the app changes it over Bluetooth;
only a status request returns it. Home Assistant asks every five minutes by
default (the MQTT status interval option), so the Video and Music switches,
which follow byte 2 of the mode report (`00` Video, `13` Music, anything else
neither), catch up with the app within that time.

Govee's Developer API rejects `dreamViewToggle` for this model ("devices not
support this instance"), so Video on is only ever the `33 05 00` frame, and
Video off sets the last color, which is what leaves Video mode.
