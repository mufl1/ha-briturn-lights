# Changelog

Notable changes are recorded here for each published release.

## Unreleased

- Added local IPv4 network discovery with a retry pass for slow bulbs.
- Added multi-select setup so several discovered bulbs can be configured at once.
- Added manual IP setup, per-bulb entities, Italian translations, and brand icons.
- Prepared HACS and Home Assistant manifest validation workflows.

## 0.1.4

- Preserve the requested brightness across color changes and small device-reported rounding differences.

## 0.1.3

- Prevent repeated RGB brightness scaling when reading bulb state.
- Preserve white brightness across color-temperature changes by combining WW and CW channel levels.

## 0.1.2

- Keep freshly commanded state briefly to prevent Home Assistant's immediate post-command poll from reverting it to stale device data.

## 0.1.1

- Serialize per-bulb commands and state polls to prevent overlapping TCP operations.
- Include exception types in command failure logs to make timeouts diagnosable.
