"""Config flow for manually adding or discovering Briturn bulbs."""
from __future__ import annotations

import asyncio
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.components import network
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.device_registry import format_mac

from .bulbs import (
    bulb_address,
    bulb_keys,
    bulb_mac,
    new_bulb_data,
    read_mac,
    with_address,
    without_mac,
)
from .const import CONF_BULB, CONF_HOSTS, DEFAULT_NAME, DOMAIN
from .discovery import get_scan_candidates
from .protocol import async_query_state


class BriturnConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        return self.async_show_menu(step_id="user", menu_options=["scan", "manual"])

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            name = user_input.get(CONF_NAME, DEFAULT_NAME).strip() or DEFAULT_NAME

            if host in self._configured_hosts():
                return self.async_abort(reason="already_configured")
            # A moved bulb's entry may still own this IP as its unique ID.
            if any(
                entry.unique_id == host for entry in self._async_current_entries()
            ):
                await self.async_set_unique_id(None)
            else:
                await self.async_set_unique_id(host)

            state = None
            try:
                state = await async_query_state(host)
            except (OSError, TimeoutError):
                errors["base"] = "cannot_connect"

            if state is None and not errors:
                errors["base"] = "cannot_connect"

            if not errors:
                mac = await self.hass.async_add_executor_job(read_mac, host)
                if self._follow_known_bulb(mac, host):
                    return self.async_abort(reason="already_configured")
                return self.async_create_entry(
                    title=name,
                    data={CONF_HOST: host, CONF_NAME: name},
                )

        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): str,
                    vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
                }
            ),
            errors=errors,
        )

    async def async_step_scan(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            hosts = sorted(set(user_input[CONF_HOSTS]))
            name = user_input.get(CONF_NAME, DEFAULT_NAME).strip() or DEFAULT_NAME
            available_hosts = set(getattr(self, "_discovered_hosts", []))
            if not hosts or not set(hosts).issubset(available_hosts):
                errors["base"] = "cannot_connect"
            else:
                if self._configured_hosts().intersection(hosts):
                    return self.async_abort(reason="already_configured")
                states = await asyncio.gather(
                    *(async_query_state(host, timeout=2.0) for host in hosts),
                    return_exceptions=True,
                )
                if any(not state or isinstance(state, BaseException) for state in states):
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=f"{name} ({len(hosts)})",
                        data={
                            **new_bulb_data(hosts, self._used_keys()),
                            CONF_NAME: name,
                        },
                    )
            hosts = getattr(self, "_discovered_hosts", [])
        else:
            discovered_hosts = await self._async_discover_hosts()
            for host in set(discovered_hosts) - self._configured_hosts():
                # A known bulb on a new IP is moved, not offered as a new bulb.
                mac = await self.hass.async_add_executor_job(read_mac, host)
                self._follow_known_bulb(mac, host)
            configured_hosts = self._configured_hosts()
            hosts = [
                host for host in discovered_hosts if host not in configured_hosts
            ]
            self._discovered_hosts = hosts
        if not hosts:
            return self.async_abort(
                reason="all_configured"
                if user_input is None
                and discovered_hosts
                and all(host in configured_hosts for host in discovered_hosts)
                else "no_devices_found"
            )
        return self.async_show_form(
            step_id="scan",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOSTS, default=hosts): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[{"value": host, "label": host} for host in hosts],
                            multiple=True,
                            mode=selector.SelectSelectorMode.LIST,
                        )
                    ),
                    vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
                }
            ),
            errors=errors,
        )

    async def async_step_dhcp(self, discovery_info: Any) -> FlowResult:
        """Follow a configured bulb to the IP address the router gave it."""
        if self._follow_known_bulb(
            format_mac(discovery_info.macaddress), discovery_info.ip
        ):
            return self.async_abort(reason="already_configured")
        # New bulbs are added only when the user asks for a scan.
        return self.async_abort(reason="no_devices_found")

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Change a bulb's IP address while keeping its entity and device."""
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        assert entry is not None
        keys = bulb_keys(entry.data)
        errors: dict[str, str] = {}

        if user_input is not None:
            key = user_input.get(CONF_BULB, keys[0])
            host = user_input[CONF_HOST].strip()
            if host != bulb_address(entry.data, key) and host in self._configured_hosts():
                return self.async_abort(reason="already_configured")
            try:
                state = await async_query_state(host)
            except (OSError, TimeoutError):
                state = None
            if state is not None:
                self.hass.config_entries.async_update_entry(
                    entry, data=with_address(without_mac(entry.data, key), key, host)
                )
                return self.async_abort(reason="reconfigure_successful")
            errors["base"] = "cannot_connect"

        schema: dict[Any, Any] = {}
        if len(keys) > 1:
            schema[vol.Required(CONF_BULB)] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {
                            "value": key,
                            "label": key
                            if (address := bulb_address(entry.data, key)) == key
                            else f"{key} → {address}",
                        }
                        for key in keys
                    ],
                    mode=selector.SelectSelectorMode.LIST,
                )
            )
        schema[vol.Required(CONF_HOST)] = str
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(schema), user_input
            ),
            errors=errors,
        )

    def _follow_known_bulb(self, mac: str | None, address: str) -> bool:
        """Point the bulb with this MAC at the address; return False if unknown."""
        if mac is None:
            return False
        for entry in self._async_current_entries():
            for key in bulb_keys(entry.data):
                if bulb_mac(entry.data, key) != mac:
                    continue
                if bulb_address(entry.data, key) != address:
                    self.hass.config_entries.async_update_entry(
                        entry, data=with_address(entry.data, key, address)
                    )
                return True
        return False

    def _configured_hosts(self) -> set[str]:
        """Return IPs already configured by this integration."""
        hosts: set[str] = set()
        for entry in self._async_current_entries():
            hosts.update(bulb_address(entry.data, key) for key in bulb_keys(entry.data))
        return hosts

    def _used_keys(self) -> set[str]:
        """Return the stable keys of all bulbs, including ones that moved."""
        return {
            key
            for entry in self._async_current_entries()
            for key in bulb_keys(entry.data)
        }

    async def _async_discover_hosts(self) -> list[str]:
        """Probe manageable IPv4 LANs for devices speaking Zengge on port 5577."""
        adapters = await network.async_get_adapters(self.hass)
        candidates = get_scan_candidates(adapters)

        semaphore = asyncio.Semaphore(48)

        async def probe(host: str) -> str | None:
            async with semaphore:
                try:
                    # The first connection may include ARP neighbor resolution.
                    # The whole scan already performs a second pass for misses.
                    # Avoid multiplying that retry inside every individual probe.
                    return (
                        host
                        if await async_query_state(host, timeout=1.5, retries=0)
                        else None
                    )
                except (OSError, TimeoutError):
                    return None

        first_pass = await asyncio.gather(*(probe(host) for host in candidates))
        found = {host for host in first_pass if host is not None}
        missed = set(candidates) - found
        if missed:
            # Retry once: the first probe can time out while ARP resolves a cold host.
            retry_results = await asyncio.gather(*(probe(host) for host in sorted(missed)))
            found.update(host for host in retry_results if host is not None)
        return sorted(found)
