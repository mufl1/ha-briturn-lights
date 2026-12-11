"""Config flow for manually adding or discovering Briturn bulbs."""
from __future__ import annotations

import asyncio
from ipaddress import ip_address, ip_network
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.components import network
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import CONF_HOSTS, DEFAULT_NAME, DOMAIN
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
            await self.async_set_unique_id(host)
            self._abort_if_unique_id_configured()

            state = None
            try:
                state = await async_query_state(host)
            except (OSError, TimeoutError):
                errors["base"] = "cannot_connect"

            if state is None and not errors:
                errors["base"] = "cannot_connect"

            if not errors:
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
                await self.async_set_unique_id("scan:" + ",".join(hosts))
                self._abort_if_unique_id_configured()
                states = await asyncio.gather(
                    *(async_query_state(host, timeout=2.0) for host in hosts),
                    return_exceptions=True,
                )
                if any(not state or isinstance(state, BaseException) for state in states):
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=f"{name} ({len(hosts)})",
                        data={CONF_HOSTS: hosts, CONF_NAME: name},
                    )
            hosts = getattr(self, "_discovered_hosts", [])
        else:
            configured_hosts = self._configured_hosts()
            discovered_hosts = await self._async_discover_hosts()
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

    def _configured_hosts(self) -> set[str]:
        """Return IPs already configured by this integration."""
        hosts: set[str] = set()
        for entry in self._async_current_entries():
            hosts.update(entry.data.get(CONF_HOSTS, []))
            if host := entry.data.get(CONF_HOST):
                hosts.add(host)
        return hosts

    async def _async_discover_hosts(self) -> list[str]:
        """Probe manageable IPv4 LANs for devices speaking Zengge on port 5577."""
        adapters = await network.async_get_adapters(self.hass)
        candidates: set[str] = set()
        for adapter in adapters:
            if not adapter["enabled"]:
                continue
            for info in adapter["ipv4"]:
                try:
                    interface = ip_network(
                        f"{info['address']}/{info['network_prefix']}", strict=False
                    )
                    address = ip_address(info["address"])
                except (KeyError, ValueError):
                    continue
                if not address.is_private or interface.num_addresses > 1024:
                    continue
                candidates.update(str(ip) for ip in interface.hosts() if ip != address)

        semaphore = asyncio.Semaphore(48)

        async def probe(host: str) -> str | None:
            async with semaphore:
                try:
                    # The first connection may include ARP neighbor resolution.
                    return host if await async_query_state(host, timeout=1.5) else None
                except (OSError, TimeoutError):
                    return None

        first_pass = await asyncio.gather(*(probe(host) for host in sorted(candidates)))
        found = {host for host in first_pass if host is not None}
        missed = candidates - found
        if missed:
            # Retry once: the first probe can time out while ARP resolves a cold host.
            retry_results = await asyncio.gather(*(probe(host) for host in sorted(missed)))
            found.update(host for host in retry_results if host is not None)
        return sorted(found)
