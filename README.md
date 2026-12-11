# Briturn Wi-Fi Lights

A community Home Assistant integration for compatible Briturn Wi-Fi bulbs. Discover bulbs on your local network, add several in one setup flow, and control them directly over LAN.

![Briturn Wi-Fi Lights icon](custom_components/briturn/brand/icon.png)

## What it does

- Scans Home Assistant's enabled local IPv4 networks for compatible bulbs.
- Lets you select and add multiple discovered bulbs in one step, or configure a bulb by IP address.
- Controls power, brightness, RGB color, and mixed warm/cool white color temperature.
- Communicates locally over TCP port `5577`; bulb control does not use a cloud service.

## Compatibility and requirements

Tested with the Briturn Wi-Fi Smart Bulb (Amazon AU B0F13RLQRM), model byte `0x35` (RGB + warm white + cool white). Other Briturn, Surplife, or Zengge-family bulbs may work when they respond to the Zengge 2014 protocol query on TCP port `5577`.

Pair bulbs to Wi-Fi first with the Briturn or Surplife mobile app. The integration does not provision Wi-Fi. Home Assistant must be able to reach the bulbs on the LAN. Guest Wi-Fi, client isolation, VLAN rules, or firewall settings can prevent discovery and control.

## Install with HACS

This is a custom HACS repository. In HACS, open **Integrations → ⋮ → Custom repositories**, add `https://github.com/mufl1/ha-briturn-lights`, and choose **Integration**. Install **Briturn Wi-Fi Lights**, then restart Home Assistant.

## Install manually

Copy the `custom_components/briturn/` directory into your Home Assistant `config/custom_components/` directory, then restart Home Assistant.

## Add bulbs

1. Open **Settings → Devices & services → Add integration**.
2. Search for **Briturn Wi-Fi Lights**.
3. Choose **Scan the local network** or enter a bulb's IP address manually.
4. In the scan results, select the bulbs to add and submit once.

The scan checks enabled local IPv4 networks up to 1,024 addresses per network. Larger subnets and bulbs on a different VLAN should be added by IP address. Reserving each bulb's IP in your router is recommended so its address remains stable.

## Troubleshooting

See [Troubleshooting](docs/troubleshooting.md) for discovery, connection, and color tips.

## Development

See [Contributing](CONTRIBUTING.md). GitHub Actions validate the HACS repository metadata and Home Assistant integration manifest on pushes and pull requests.

## Credits

- [vikstrous/zengge-lightcontrol](https://github.com/vikstrous/zengge-lightcontrol) — Zengge 2014 protocol reference.
- [Danielhiversen/flux_led](https://github.com/Danielhiversen/flux_led) — support for Zengge/Magic Home protocol variants.
- [rdircio/briturnplug](https://github.com/rdircio/briturnplug) — Briturn device protocol reference.

## License

This project is distributed under the [MIT License](LICENSE). The license notice and upstream attributions are retained.
