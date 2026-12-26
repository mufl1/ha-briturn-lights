# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Home Assistant custom integration (HACS, domain `briturn`) that controls Briturn / Zengge-2014 Wi-Fi bulbs directly over LAN TCP port 5577. No runtime dependencies beyond Home Assistant (minimum 2024.1.0).

## Commands

Tests use only the standard library; Home Assistant does not need to be installed. Run from the repo root. CI uses Python 3.12.

```bash
python3 -m unittest discover -s tests -v          # all tests
python3 -m unittest tests.test_protocol           # one module
python3 -m unittest tests.test_protocol.ProtocolNetworkTests.test_query_retries_one_partial_response
python3 -m compileall -q custom_components        # syntax check, including the HA-dependent files
```

There is no build step or configured linter. `hassfest` and HACS validation run only in GitHub Actions.

## Architecture

**Pure vs. HA-dependent modules.** `protocol.py`, `color.py`, `discovery.py` and `bulbs.py` must import neither `homeassistant` nor sibling modules (no relative imports): `tests/module_loader.py` loads each one standalone by file path. `light.py`, `config_flow.py` and `__init__.py` depend on Home Assistant and have no automated tests, so put testable logic in the pure modules.

**Protocol (`protocol.py`).** Each frame opens its own TCP connection and ends in a sum-of-bytes checksum. The bulb does not acknowledge writes; only the state query gets a (14-byte) reply.
- A per-device lock covers both commands and polls. Color + power-on is two frames sent under one lock acquisition, so a poll cannot land between them; use the `*_and_power` helpers for this.
- Global semaphores allow 2 concurrent commands and 48 concurrent queries. The lock is taken before the semaphore. These resources are stored on the event loop object, not at module level.
- `_rw_unlocked` retries once by default and expects the caller to hold the lock and semaphore. Discovery passes `retries=0` because the scan already makes a second pass over hosts that missed.

**State handling (`light.py`).** Entities poll every 30 s, with no coordinator. Several pieces exist to prevent specific past regressions:
- `_optimistic_state_until` skips polls for 1 s after a command, because HA polls immediately and the bulb may still report its old state.
- `_target_brightness` keeps the requested brightness when the bulb reports a slightly different value (within max(5, 3%)); larger differences are accepted as changes made in the vendor app.
- RGB frames have no brightness field: brightness is baked into the channels. `_unscaled_rgb` holds the original color so scaling does not compound.
- White brightness is `ww + cw`, not the maximum; `kelvin_to_ww_cw` derives one channel from the other so the sum is exact.
- Failed commands raise `HomeAssistantError`; failed polls only mark the entity unavailable.

**Two config entry shapes.** Manual setup stores `host` (one bulb); scan setup stores `hosts` (several bulbs in one entry). They use different entity unique IDs and device identifiers (`entry_id` alone vs. including the host). Changing either breaks existing installations. Code that reads entries must handle both shapes, as `_configured_hosts()` does.

**Bulb identity vs. address (`bulbs.py`).** The IP in `host`/`hosts` is a stable key, not necessarily where the bulb is. `addresses` in the entry data overrides the current IP per key and `macs` holds learned MACs; always resolve through `bulb_address()`. Entities read `entry.data` live, so an address change needs no reload.
- MACs are learned from `/proc/net/arp` after a successful poll. `async_step_dhcp`, scan and manual setup then move a known bulb instead of adding it again.
- The manifest has two DHCP matchers on purpose: `registered_devices`, and the vendor prefix for when another integration (e.g. the router's) owns the device with that MAC.
- A new bulb on an IP that is already a moved bulb's key gets a suffixed key (`<ip>-2`).

## Conventions

- Never change the `briturn` domain. Keep runtime files inside `custom_components/briturn/`.
- `strings.json` and `translations/en.json` are identical; update both, plus `translations/it.json`.
- User-visible behavior changes also need `README.md`, `README.it.md` and, where relevant, `docs/troubleshooting.md`.
- Keep `manifest.json` keys sorted: `domain`, `name`, then alphabetical (a hassfest requirement).
- Record changes under `Unreleased` in `CHANGELOG.md`.
- Release: the `manifest.json` version, changelog heading and git tag must match, with no `v` prefix (e.g. `0.1.6`). Pushing the tag after merging to `main` creates the GitHub release.
