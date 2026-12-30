# Remote Tapo Hub for Home Assistant

Read **TP-Link Tapo hub sensors** (H100/H200 children: T310/T315 temperature & humidity, T100 motion, T110 contact,
T300 water leak) through **TP-Link's cloud**, for hubs that Home Assistant **can't reach on its local network**.

Typical case: a Tapo hub at another house (parents, holiday home, office) that shows up fine in the Tapo app, with
no VPN or always-on computer at that site.

> If Home Assistant *can* reach the hub on your LAN, use the built-in
> [TP-Link Smart Home](https://www.home-assistant.io/integrations/tplink/) integration instead: it is local and instant.

## What you get

Every sensor you choose becomes a **device** in Home Assistant, with:

| Sensor model | Entities |
| --- | --- |
| T310, T315 | Temperature, Humidity |
| T100 | Motion |
| T110 | Door (open/closed) |
| T300 | Moisture (water leak) |
| all | Connectivity (online in the Tapo cloud), Battery low |

When the Tapo cloud marks a sensor offline, its readings become **unavailable** (no stale values).

The protocol investigation behind this integration is documented in
[Reading a Remote Tapo Hub Through Its Cloud API](https://binarypanda.me/posts/remote-tapo-hub-home-assistant/).

## Install

### HACS

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/zen29d/ha-tapo-remote`, category **Integration**.
2. Install **Remote Tapo Hub**, then restart Home Assistant.

### Manual

Copy `custom_components/tapo_remote` into your `config/custom_components/` folder and restart Home Assistant.

## Set up

1. **Settings → Devices & services → Add integration → Remote Tapo Hub**.
2. Log in with your Tapo app email and password. If your account uses two-step verification, enter the code
   TP-Link emails you.
3. Choose the sensors to add.

Later: the integration's **Configure** button changes the sensors and the update interval (default 5 minutes,
1–60).

## How it works

The integration logs in to the Tapo cloud the way the Tapo Android app does, then reads each sensor's **last
reported state** from TP-Link's IoT app server, which is the same data the Tapo app shows when you are away from home.

- **Read-only.** After login it only sends GET requests and can't change or control any device.
- **Cloud polling.** Readings are as fresh as what the sensors last sent to the cloud. Battery sensors report every
  few minutes, so this is fine for temperature and humidity, and slow for motion and doors.
- **Your login** is stored in Home Assistant's config entry, like other cloud integrations, and is sent only to
  TP-Link. The session token is reused and refreshed, so it doesn't log in again on every poll.
- TP-Link may email you a "new login" notice the first time. Your Tapo app stays logged in.

## Trust and data flow

![Remote Tapo Hub trust and data flow](https://binarypanda.me/assets/images/tapo_remote/data-flow.png)

The integration crosses one external trust boundary: Home Assistant sends account requests and read-only state
requests to TP-Link's cloud over TLS. It does not connect directly to the remote hub.

| Data | Destination or storage | Why |
| --- | --- | --- |
| Email, password and optional MFA code | TP-Link account API | Establish the Tapo session |
| Email, password, terminal ID and session tokens | Home Assistant config entry | Reuse and refresh the session after restart |
| Selected sensor IDs | Home Assistant config entry | Decide which devices to create |
| Device metadata and shadow state | Home Assistant entity state | Publish the selected readings |

The integration does not add its own encryption to Home Assistant's config storage. Protect the Home Assistant
configuration directory and backups as credential-bearing data. The app access key and signing key in `api.py`
identify the Tapo Android client; they are not the user's account credentials.

Downloaded diagnostics exclude the email, password, session state, selected sensor IDs and device names. They include
model, device type, firmware, online state, and only the sensor fields the integration consumes. Review a diagnostics
file before sharing it because temperature, humidity, motion, contact and leak state can still reveal activity.

## Limitations

- **Unofficial API.** TP-Link doesn't document it and may change it at any time. If that happens, the
  sensors become unavailable. Please open an issue.
- Only hub **child sensors** are supported: no plugs, bulbs, cameras or hubs, and no control.
- Tested with H100 + T310. T100/T110/T300 field names follow the local protocol; reports welcome.
- Buttons (S200B/S200D) have no state in the cloud and aren't added.

## Troubleshooting

- **"Wrong email/password"**: use the Tapo app login (TP-Link ID). The account must be the hub's owner.
- **Re-login asked**: the cloud rejected the saved session. Enter the password, plus the emailed code if asked.
- **Diagnostics**: Settings → Devices & services → Remote Tapo Hub → ⋮ → **Download diagnostics**. Credentials, session
  state, selected sensor IDs and device names are removed, but readings remain; check the file before posting it.

## Credits

- Tapo cloud login (V2 API, request signing):
  [piekstra/tplink-cloud-api](https://github.com/piekstra/tplink-cloud-api) (GPL-3.0).
- IoT "shadow" state API: [Aulig/solaredge-tplink-control](https://github.com/Aulig/solaredge-tplink-control).

## License

[GPL-3.0](LICENSE).

*Unofficial project, not affiliated with or endorsed by TP-Link. Tapo is a trademark of TP-Link.*
