# Changelog

Notable changes are recorded here for each published release.

## Unreleased

## 0.1.5

- Limit concurrent TCP traffic to the bulbs and retry transient command timeouts once.
- Surface failed bulb commands so partial group changes are visible in Home Assistant.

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
- Add local IPv4 network discovery with a retry pass for slow bulbs.
- Add multi-select setup so several discovered bulbs can be configured at once.
- Add manual IP setup, per-bulb entities, Italian translations, and brand icons.
- Prepare HACS and Home Assistant manifest validation workflows.
