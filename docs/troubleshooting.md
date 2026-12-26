# Troubleshooting

## The network scan finds no bulbs

- Confirm that every bulb has already been paired with Wi-Fi in the Briturn or Surplife app and is powered on.
- Check that Home Assistant and the bulbs can communicate on the same local network. Guest Wi-Fi and wireless client isolation commonly block device-to-device traffic.
- The scan probes enabled IPv4 networks with at most 1,024 addresses. Add the bulb by IP if its subnet is larger or it is on another VLAN.
- Use the router's connected-device list to find the bulb's current IP address. A DHCP reservation helps keep it stable.

## A bulb is found but cannot be added or controlled

The bulb must be reachable from Home Assistant on TCP port `5577`. Check router firewall rules and VLAN ACLs. The integration controls bulbs on the LAN and does not connect through the vendor cloud.

If adding manually, enter the bulb's current IPv4 address.

## A bulb went offline after its IP address changed

The integration learns each bulb's MAC address while the bulb is online, then uses Home Assistant's DHCP discovery to follow it to a new IP. The entity keeps its ID and name, so a name such as "Light 100" may no longer match the IP. Running **Scan the local network** also updates known bulbs.

This needs Home Assistant on Linux with direct access to the bulbs' LAN. It does not work across VLANs, in a container without host networking, behind a repeater that hides MAC addresses, or for a bulb that has not been online since this feature was installed. In those cases, open the integration entry's menu, choose **Reconfigure**, and enter the new IP.

Reserving each bulb's address in the router avoids the problem altogether.

## Only some bulbs are discovered

Discovery retries devices that do not answer the first probe. Some Wi-Fi access points still filter local traffic or rate-limit new connections. Check the router's client list and add any remaining bulbs manually by IP.

## White temperature or color does not look right

Bulb models can differ in their RGB and warm/cool white hardware. The integration is tested with the Briturn model listed in the README; compatible protocol responses do not guarantee that every bulb has identical color channels.

## Where to report a problem

Open a [GitHub issue](https://github.com/mufl1/ha-briturn-lights/issues) and include:

- Home Assistant version.
- Integration version.
- Bulb model and whether it is paired and reachable.
- Whether discovery or manual setup was used.
- Relevant error text from **Settings → System → Logs**.

Do not include passwords, access tokens, or unrelated Home Assistant logs.
