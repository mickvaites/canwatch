# Using canwatch on a Tesla Model 3 or Model Y

canwatch runs on a Tesla Model 3 or Model Y with **no code changes**. What changes is **where you plug it in**. The car's own OBD-II socket carries too little traffic to learn from, so you tap the vehicle CAN bus at the diagnostic connector behind the rear of the centre console, using an off-the-shelf adapter harness. That harness ends in a standard OBD-II socket, so the canwatch lead in [OBD_KIT.md](OBD_KIT.md) plugs straight into it. The parts list is in `tesla_kit.csv`.

The Raspberry Pi build is in [canwatch](https://github.com/mickvaites/canwatch); both ESP32 builds are in [canwatchesp32](https://github.com/mickvaites/canwatchesp32).

![canwatch on a Tesla Model 3 or Model Y](figures/fig8_tesla.png)

## Why not the OBD-II socket under the dashboard?

UK (European) Model 3s built from January 2019 and Model Ys built from late 2020 have a J1962 OBD-II socket (X181) under the left of the dashboard, sometimes behind the footwell cover. Tesla's service bulletin CD-20-17-001 says that its pins 6 and 14 carry a 500 kbit/s CAN pair, but this is Tesla's **third-party CAN interface**, meant for devices such as taxi meters and trackers. Its documented content is a single taxi-meter message (ID 0x261: sleep, power state, speed), and owners who have logged it report almost no other traffic. canwatch learns what is normal from the full traffic between the car's modules, so on this socket it would learn almost nothing and could only see attacks on those few messages. Cars built from April 2024 also use this socket for Ethernet (DoIP) diagnostics.

## Where to connect: the rear-console diagnostic connector

The connector sits behind a clip-off cover at the **rear of the centre console**, at floor level, reached from the back seat. On Model 3s built from 2019 and on every Model Y it is a 26-pin connector. Model 3s built before 2019 use a 20-pin version, but UK deliveries started in mid-2019, so UK cars should have the 26-pin one. On both, the **vehicle CAN bus** is on pins 18 (CAN-Low) and 19 (CAN-High) and runs at **500 kbit/s**. A logged 2019 Model 3 showed about 300 IDs and about 2,700 frames per second on it, which is the kind of rich, periodic traffic canwatch is built for.

**Buy a ready-made adapter harness**, not a home-made one. It plugs in line between the car's connector and the console's connector, so everything stays connected, and it brings the vehicle CAN bus and a 12 V supply out to a female OBD-II socket:

| Harness OBD-II socket pin | Signal |
|---|---|
| 6 | Vehicle CAN-High (car pin 19) |
| 14 | Vehicle CAN-Low (car pin 18) |
| 16 | +12 V, on only while the car is awake |
| 4 and 5 | Ground (check with a meter: some harnesses wire only one of them) |

Which harness fits which car, according to sellers' fit lists:

| Car | Harness |
|---|---|
| Model 3 built from early 2019 to about October 2023 | 26-pin rear-console harness ("Model 3 / Model Y, post January 2019") |
| Model Y built from 2020 to early 2025 | the same 26-pin rear-console harness |
| Model 3 "Highland" (from about October 2023) and Model Y "Juniper" (from about February 2025) | a different 20-pin harness; sellers place it elsewhere in the car |

On Model Ys built from 2022 the metal behind the console cover was redesigned, and owners report that some bulkier harnesses stop the cover from closing. Choose a slim harness with a short flying lead, and rotate the joined connectors to make room before refitting the cover. Each car needs its own harness. Learn a model on each car too: canwatch does not yet come with a shared baseline, although tests on recorded drives suggest that one learned from about ten cars of the same model could serve most cars of that model. You can move one canwatch box between cars, but load that car's model each time.

Harnesses are sold for "Model 3 / Model Y" under names such as *Tesla OBD-II diagnostic adapter cable* (EVoffer, Enhauto, GPS-tracker suppliers, Amazon UK, eBay UK). Vendors sell different versions for different build dates, and the 2024+ Model 3 ("Highland") and 2025+ Model Y ("Juniper") may need their own. **Check the vendor's fit list against your car's model and build date** (on the touchscreen under *Software → Additional Vehicle Information*, or on the VIN) before you buy.

## Fitting

1. Park, then power the car down fully from the touchscreen (*Controls → Safety → Power Off*). Wait until the screen stays dark.
2. From the back seat, unclip the cover at the bottom of the rear of the centre console with a plastic trim tool (it is held by about five clips).
3. Unplug the car's connector from the console, plug the harness in between, and make sure both latches click.
4. Run the harness's OBD-II socket to where the box will live (under a rear seat, or into the console bin) and refit the cover.
5. Plug the canwatch lead into the harness socket. Set the box's termination **OFF** and the bit rate to **500000** (the default in all builds).

## What changes in each build

| Build | Change for a Tesla |
|---|---|
| Raspberry Pi | None in the software. Keep `can0` listen-only. Power the Pi from one of the car's USB-C ports or the 12 V socket (centre console); they switch off when the car sleeps. |
| Feather or Nano + CAN Pal | None in the software. Power from a car USB-C port. A 300-ID model fits easily: the model takes a few kilobytes. |
| Waveshare ESP32-S3-RS485-CAN | None in the software. It can take its power from pin 16 of the harness socket through the 1 A fuse. That supply is only on while the car is awake, so it does not drain the battery when the car sleeps. |

`find-bitrate.sh` (Pi) or the record mode (ESP32) should show a busy bus within seconds of opening a door. If the bus is quiet, check the harness is the right version and is seated properly.

## Learning drives on a Tesla

A Tesla has more distinct operating states than a combustion car, and the bus looks different in each. Record a learning capture for each state you want canwatch to treat as normal. For example, use these tags with `record --tag` or `serial_record.py --tag`:

`wake` (door opened, car waking), `park` (awake, in Park), `ac_charge` (home or AC charging), `dc_charge` (Supercharger), `climate` (climate on while parked, including Dog or Camp mode), `sentry` (Sentry Mode), `urban`, `motorway`, `autopilot` (driver assistance active), `reverse` (reversing and parking manoeuvres).

Then record one ordinary 30-minute drive, tagged `calibrate`, to set the threshold. When the car goes to sleep the bus falls silent. canwatch treats a gap of more than 3 s as a fresh start, so sleep and wake are handled. Expect some alerts in the first weeks after a Tesla software update, because updates can change which messages are sent and how often. Re-record and rebuild the model after a major update.

## Before you fit it

- **Warranty.** Tesla's bulletin says it does not support third-party equipment, that it treats it as a non-standard modification, and that faults it causes may not be covered by warranty. The harness is removable and leaves no trace once unplugged, but the risk is yours.
- **Listen-only.** The vehicle bus carries messages the car depends on. Use the Pi or the Feather + CAN Pal build, which are listen-only in hardware as well as software, or check the Waveshare build's startup banner over USB before you plug it in.
- **Other buses.** The chassis bus and the party bus aren't on this harness. This guide covers the vehicle bus only.
- Nothing in this guide has been tested on a Tesla yet. The pins, bit rate and traffic figures come from Tesla's bulletin, harness vendors' documentation and published logging write-ups.

Sources: Zverski, [Scan My Tesla diagnostics guide](https://tesla.zverski.eu/en/articles/all-scan-my-tesla-diagnostics) (harness by build date); Tesla Motors Club, [OHP adapter in a 2022 Model Y](https://teslamotorsclub.com/tmc/threads/ohp-obd-ii-adapter-in-a-2022-7say-1nf3-model-y.252549/) (cover fit); Tesla service bulletin [CD-20-17-001, Model 3/Y third-party CAN bus interface](https://service.tesla.com/docs/ServiceBulletins/External/CD/CD-20-17-001_Model_3Y_Third-Party_CAN_Bus_Interface_R4.pdf) (revision 4; Tesla had withdrawn it from this address by 20 December 2026, and revision 1 is on [iFixit](https://www.ifixit.com/Document/D5fpAqTjwvhe3E42), free account needed); Tesla Model Y service manual, [Toolbox connect and disconnect](https://service.tesla.com/docs/ModelY/ServiceManual/en-us/GUID-1255FAF4-AB26-4104-91E0-132F0AAFF872.html) (DoIP from April 2024); TeslaTap, [Extracting internal vehicle data](https://teslatap.com/modifications/extracting-internal-vehicle-data/) (connector location, 20-pin and 26-pin, vehicle CAN on pins 18 and 19); AutoPi, [Tesla OBD-II adapter for Model 3/Y](https://docs.autopi.io/hardware/accessories/tesla-obd2-adapter-model-3-y/) (pin mapping); CSS Electronics, [Tesla Model 3 CAN data case study](https://csselectronics.com/pages/tesla-data-dashboard-telematics-can-bus-grafana) (traffic volume).
