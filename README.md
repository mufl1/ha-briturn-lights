# Briturn Wi-Fi Lights

[![Latest release](https://img.shields.io/github/v/release/mufl1/ha-briturn-lights?display_name=tag&sort=semver)](https://github.com/mufl1/ha-briturn-lights/releases)
[![Hassfest](https://github.com/mufl1/ha-briturn-lights/actions/workflows/hassfest.yaml/badge.svg?branch=main)](https://github.com/mufl1/ha-briturn-lights/actions/workflows/hassfest.yaml)
[![HACS validation](https://github.com/mufl1/ha-briturn-lights/actions/workflows/validate-hacs.yaml/badge.svg?branch=main)](https://github.com/mufl1/ha-briturn-lights/actions/workflows/validate-hacs.yaml)
[![HACS custom repository](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.dev/docs/faq/custom_repositories/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Local Home Assistant integration for discovering and controlling compatible Briturn Wi-Fi bulbs.**

[Italiano](README.it.md)

![Briturn Wi-Fi Lights icon](custom_components/briturn/brand/icon.png)

## Features

- Discover compatible bulbs on enabled local IPv4 networks.
- Select and add multiple discovered bulbs in one setup flow, or add one by IP address.
- Control power, brightness, RGB color, and warm/cool white color temperature.
- Send commands directly over the local network; no cloud account is used by this integration.
- Follow known bulbs when the router changes their IP address.
- Limit concurrent bulb connections and retry a transient command timeout once.

## Compatibility

Requires Home Assistant **2024.1.0** or newer. Tested with the **Briturn Wi-Fi Smart Bulb** (Amazon AU **B0F13RLQRM**, model byte `0x35`, RGB + warm white + cool white) on Home Assistant **2026.12**. Other Briturn, Surplife, or Zengge-family bulbs may work if they support the Zengge 2014 protocol on TCP port `5577`.

Pair bulbs with the Briturn or Surplife mobile app before adding them to Home Assistant. This integration does not provision Wi-Fi. Home Assistant must be able to reach each bulb on the LAN. Guest Wi-Fi, client isolation, VLAN rules, or firewall settings can block discovery or control.

## Installation with HACS

This project is distributed as a **custom HACS repository**:

1. In HACS, open **Integrations** and select **⋮ → Custom repositories**.
2. Add `https://github.com/mufl1/ha-briturn-lights` and choose **Integration**.
3. Install **Briturn Wi-Fi Lights** and restart Home Assistant.
4. Open **Settings → Devices & services → Add integration** and search for **Briturn Wi-Fi Lights**.

## Manual installation

Copy `custom_components/briturn/` into `config/custom_components/briturn/` and restart Home Assistant. Then add the integration from **Settings → Devices & services**.

## Setup

Choose **Scan the local network** to find bulbs, select the devices you want, and submit once. You can also choose **Enter IP address manually**.

The scan checks enabled local IPv4 networks with up to 1,024 addresses. For larger subnets or bulbs on another VLAN, use manual setup. Reserving each bulb's IP address in the router is still recommended; see [IP address changes](docs/troubleshooting.md#a-bulb-went-offline-after-its-ip-address-changed).

## Troubleshooting and support

See the [troubleshooting guide](docs/troubleshooting.md) first. For help, open a [bug report](https://github.com/mufl1/ha-briturn-lights/issues/new?template=bug_report.yml) or a [compatibility report](https://github.com/mufl1/ha-briturn-lights/issues/new?template=compatibility_report.yml). Remove credentials, Wi-Fi details, and unrelated personal information from logs before posting.

## Contributing

Pull requests and reports for additional bulb variants are welcome. Read [Contributing](CONTRIBUTING.md) before opening a change.

## Credits and license

Protocol references and attribution are listed in the [MIT license](LICENSE). This project retains the applicable upstream copyright notices.
