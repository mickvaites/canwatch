# canwatch: a listen-only retrofit prototype of the v2 detector (thesis Section 9.3)

canwatch is a small box (this repository is the Raspberry Pi version; cheaper ESP32 versions are in [canwatchesp32](https://github.com/mickvaites/canwatchesp32)) that plugs into a car's OBD-II port, listens to the CAN bus without ever transmitting, and raises an alert, naming the responsible message ID, when any ID starts arriving faster than it normally does in the car's current operating state. It is the v2 per-ID rate detector of Chapter 6, rebuilt for a Raspberry Pi, with the operating-state recognition of Section 7.3 as an optional layer.

![How it connects](figures/fig1_wiring.png)

![What the software does](figures/fig2_how_it_decides.png)

## 1. Design choices

| Requirement in Section 9.3 | How the prototype meets it |
|---|---|
| A counter, a median and a spread per ID, about 100 IDs, one comparison a second | `canwatch/model.py`: one integer counter per ID, closed every second and compared with the learned median and spread. Uses well under 1% of a Pi 4. |
| Raspberry Pi with a CAN interface for a first prototype | Raspberry Pi 4 + Waveshare 2-CH CAN FD HAT (MCP2518FD). The Pi was chosen over an Arduino because it runs the thesis Python code unchanged, stores recordings for learning, and serves a phone dashboard over Wi-Fi. Section 8 says how to move to a microcontroller later. |
| Connected to the OBD-II port in listen-only mode, so it can never place frames on the bus | The CAN controller is put in the kernel's LISTEN-ONLY mode by `setup/can0-listen-only.sh`, which refuses to continue if the mode did not take. In this mode the MCP2518FD does not drive the bus at all: no data frames, no acknowledgements, no error frames. The program opens the bus only to receive. The HAT is also galvanically isolated, so a fault on the Pi side cannot reach the car's wiring. |
| A learning period covering every operating state | `canwatch.py record --tag <state>` records drives tagged with the state you are in; `build` learns from all of them and sets the threshold on a separate drive (Section 5). |
| A way to recognise the current state | `build` finds the states from which IDs are present in each second (the presence patterns of the Section 7.3 state grammar), names them after your tags, and learns a median and spread per ID per state. `watch --states` uses them. |
| Cautions: security gateways and plug-in devices as an attack surface | Section 6 covers both: `find-bitrate.sh` shows quickly whether the port carries broadcast traffic, and the box has no transmit path, no Bluetooth, and Wi-Fi limited to its own dashboard. |

**Why the state layer is off by default.** On ROAD the learned model has one state (the same ~105 IDs are present in every second, whether the car is idling or driving), so `--states` gives exactly the same results as plain v2. On the can-train-and-test vehicles the state grammar fixed some false alarms but added others (Chapter 7). Treat it as an experiment to switch on once you have recordings from your own car.

## 2. Bill of materials

Full list with suppliers and purposes: [`bill_of_materials.csv`](bill_of_materials.csv). Prices include VAT; two were checked at The Pi Hut on 17 and 18 December 2026, the rest are typical prices to confirm when ordering.

| # | Part | Qty | Price |
|---|---|---|---|
| 1 | Raspberry Pi 4 Model B, 1 GB | 1 | £33.60 |
| 2 | Waveshare 2-CH Isolated CAN FD HAT (MCP2518FD) | 1 | £44.10 |
| 3 | microSD card 32 GB, A1/A2 | 1 | ~£9 |
| 4 | OBD-II J1962 male to open-ended pigtail cable, about 1 m | 1 | ~£10 |
| 5 | 12 V car socket to USB-C adapter, 5 V 3 A | 1 | ~£12 |
| 6 | USB-C cable, 1 m, 3 A | 1 | ~£5 |
| 7 | Raspberry Pi 15 W USB-C power supply (bench) | 1 | £7.70 |
| 8 | M2.5 nylon standoff kit | 1 | ~£5 |
| 9 | Ventilated ABS enclosure, about 120 × 90 × 50 mm | 1 | ~£9 |
| 10 | PG7 cable gland, 0.5 mm² ferrules, heat-shrink | 1 | ~£4 |
| 11 | Pi 4 heatsink set | 1 | ~£3 |
| 12 | 3 jumper wires (bench test) | 1 | ~£2 |
| | **Total** | | **about £145** |

Tools: multimeter, small screwdriver, ferrule crimper, a laptop. Optional: a DS3231 real-time clock (or a Raspberry Pi 5, which has one) so alerts carry the true time when the car has no network.

## 3. Build the hardware

1. Stick the heatsinks on the Pi. Fit the HAT on the 40-pin header with the standoffs.
2. On the HAT, leave the mode jumper at **A** (as shipped) and the logic level at 3.3 V. Set the **CAN_0 120 Ω termination to OFF**: the car's bus is already terminated at both ends, and the box is only a short tap.
3. Find the pigtail wires for OBD pins **5 (signal ground), 6 (CAN-High) and 14 (CAN-Low)** with the multimeter in continuity mode. Do not trust the colours. Crimp a ferrule on each. [OBD_KIT.md](OBD_KIT.md) lists the parts for the lead and the pins each build uses.
4. Connect pin 6 to CAN_0 **H**, pin 14 to CAN_0 **L**, pin 5 to CAN_0 **GND** (labelled G or GND on the board, check the silkscreen). Cut back and heat-shrink every other wire, especially **pin 16 (+12 V battery)**, which stays unconnected.
5. Put the stack in the enclosure, with the pigtail through the cable gland and a hole for the USB-C lead.

Power comes from the car's 12 V socket through the USB-C adapter. That way the box switches off with the ignition on most cars and cannot drain the battery. (The HAT also has an 8–28 V input that could take pin 16, but that would run the Pi from the permanent battery feed; leave it for a later version with a fuse and an ignition sense.)

## 4. Install the software

1. Flash **Raspberry Pi OS Lite (64-bit)** with Raspberry Pi Imager. In its settings, set a host name (`canwatch`), user, Wi-Fi and enable SSH.
2. Copy this folder to the Pi and install:
   ```
   scp -r prototype canwatch.local:
   ssh canwatch.local
   cd prototype && sudo ./setup/install.sh && sudo reboot
   ```
   `install.sh` installs `python3-numpy`, `python3-can` and `can-utils`, copies the code to `/opt/canwatch`, adds the HAT overlays to `/boot/firmware/config.txt` (contents in `setup/config.txt.snippet`) and installs the systemd service without enabling it.
3. After the reboot, check that the two CAN interfaces exist: `ip link show can0` and `ip link show can1`.

## 5. Bench test (no car needed)

![Bench test](figures/fig3_bench_test.png)

1. Link CAN_0 to CAN_1 with three jumper wires (H–H, L–L, GND–GND) and set **both** termination jumpers ON.
2. Copy a ROAD normal capture and an attack capture to the Pi and build a model from ROAD:
   ```
   python3 /opt/canwatch/canwatch/canwatch.py build --learn ambient_dyno_drive_basic_long.log \
       --calibrate ambient_dyno_drive_extended_long.log --budget 0.01 -o road_model.json
   sudo /opt/canwatch/setup/bench-test.sh road_model.json max_speedometer_attack_1.log
   ```
3. You should see alerts such as `ID 0D0 sent 200 frames in 1 s (normally 100)` from about 42 s into the capture. Open `http://canwatch.local:8080/` on your phone to watch the score line cross the threshold.

On the bench can0 runs in normal mode, because with only two nodes on the wire one of them must acknowledge frames. In the car it is always listen-only. `setup/vcan-test.sh` does the same test on any Linux machine with no hardware at all.

## 6. In the car

**Before you start.** Use a car you own or have permission to instrument, and do the first sessions parked or on private ground. Many newer cars put the OBD-II port behind a security gateway that only passes diagnostic traffic (in 87 of 108 recordings where the port was confirmed connected, it showed no live traffic) (Section 2.1: on a car like the Peugeot 208 the port carries only what the gateway forwards). If `find-bitrate.sh` shows no traffic with the ignition on, that is the likely reason, and the box would need to be wired to a bus behind the gateway, which is a bigger step. For a **Tesla Model 3 or Model Y**, see [TESLA.md](TESLA.md): the box plugs into the vehicle bus behind the rear of the centre console through an off-the-shelf adapter harness, with no code changes. A plug-in device is itself an attack surface: this one has no transmit path, but keep its SSH password strong and its Wi-Fi off the internet.

1. **Connect** the pigtail to the OBD-II port and the USB-C lead to the 12 V socket. Ignition on.
2. **Find the bit rate**: `sudo /opt/canwatch/setup/find-bitrate.sh`. It tries 500, 250, 125 and 1000 kbit/s, all in listen-only mode, so a wrong guess is harmless. Most cars use 500 kbit/s. If yours differs, change `BITRATE` in `/etc/systemd/system/canwatch.service`.
3. **Learn** (about 2 hours of driving over a few days). Bring can0 up listen-only, then record each operating state, one recording per state per session:
   ```
   sudo /opt/canwatch/setup/can0-listen-only.sh 500000
   cd /var/lib/canwatch
   sudo python3 /opt/canwatch/canwatch/canwatch.py record --tag ignition_on --minutes 5
   sudo python3 /opt/canwatch/canwatch/canwatch.py record --tag idle --minutes 10
   sudo python3 /opt/canwatch/canwatch/canwatch.py record --tag urban --minutes 20
   ```

   | Tag | Minutes | What to do |
   |---|---|---|
   | `ignition_on` | 5 | Ignition on, engine off; work windows, lights, locks |
   | `cold_start` | 5 | First start of the day, then idle |
   | `idle` | 10 | Engine running, parked; A/C on and off, infotainment |
   | `urban` | 20 | Town driving, including stop-start |
   | `motorway` | 20 | Steady high speed, cruise control |
   | `parking` | 5 | Reverse, parking sensors, full steering lock |
   | `night_rain` | 10 | Headlights, wipers, heated screen |
   | `calibrate` | 30+ | One separate, ordinary mixed drive, for the threshold only |

4. **Build the model** on the Pi (or on a laptop, it is the same code):
   ```
   sudo python3 /opt/canwatch/canwatch/canwatch.py build --learn 'learn/*.log' \
        --calibrate 'learn/calibrate__*.log' -o model.json
   ```
   It prints the number of IDs, the threshold and the states it found, named after your tags. The default false-alarm budget is 0.001, about one alarm per 17 minutes of normal driving at worst; the thesis used 0.01.
5. **Watch**: `sudo systemctl enable --now canwatch`. From then on the box starts with the car. The green LED blinks once a second while it watches; the red LED flashes for 10 s after an alert. Alerts go to `/var/lib/canwatch/alerts.jsonl` (one JSON line each, with score, state and the named ID) and the raw frames from about 10 s before to 5 s after each alert go to `/var/lib/canwatch/evidence/`. These evidence files are candump logs, so they can be replayed or opened in any CAN tool.
6. To try the state layer, add `--states` to the `ExecStart` line of the service.

## 7. Tests run for this design (18 Dec 2026)

`tests/test_on_road.py` runs the exact streaming code the Pi runs over the ROAD dataset, the Chapter 5 set-up (learn on `ambient_dyno_drive_basic_long`, calibrate on `ambient_dyno_drive_extended_long`):

| Budget | Injected attack seconds detected | Alerts naming the injected ID | False alarms in attack captures | Alerts in 10 other normal captures (8,724 s) |
|---|---|---|---|---|
| 0.01 (thesis) | 326 of 328 (99.4%) | 319 of 326 (97.9%) | 0 of 360 s | 58 |
| 0.001 (box default) | 321 of 328 (97.9%) | 314 of 321 (97.8%) | 0 of 360 s | 10 |

The 0.01 results match the 18 December re-run of Chapter 5 alert for alert (threshold 3.00). Masquerade attacks remain out of reach (24 of 321 seconds), as in the thesis. The detector processed about 1.1 million frames per second on the test machine; a Pi 4 is several times slower, but a fully loaded 500 kbit/s bus carries at most about 4,000 frames per second, so there is a wide margin. The code was not run on a physical Pi or HAT for this write-up: the first bench test in Section 5 is that check.

## 8. From prototype to microcontroller

Once the model is learned, watching needs only the arrays in `model.json`: about 100 IDs × (median, spread) as 16-bit integers, plus a lookup from ID to index. That fits easily in an STM32 or ESP32 with a built-in CAN controller (ESP32 "TWAI" has a listen-only mode) and a transceiver such as the SN65HVD230. The learning and building would stay on a laptop; the microcontroller would only count, compare and raise an alert. This is the production path Section 9.3 points to; Section 9 below points to the first versions of it, in the [canwatchesp32](https://github.com/mickvaites/canwatchesp32) repository.

## 9. ESP32 versions (separate repository)

The cheaper microcontroller versions of this detector now live in their own repository, [canwatchesp32](https://github.com/mickvaites/canwatchesp32). They run the same v2 detector, with models built by `canwatch/canwatch.py` on a laptop, and come in two builds:

- **Adafruit Feather ESP32-S3 + CAN Pal** on stripboard, about £63. It is listen-only in hardware as well as software, because the transceiver's silent pin is tied high.
- **Waveshare ESP32-S3-RS485-CAN**, about £38. It is a ready-made board that needs no soldering, but it is listen-only in software only.

Both use the same OBD-II lead as this build ([OBD_KIT.md](OBD_KIT.md)). This Raspberry Pi build stays the reference: it is the only one with the state layer, the dashboard and evidence files, and its second CAN channel is the bench bus used to test the ESP32 builds.

## Prior work

canwatch builds on published research and is not the first detector of its kind. The closest work:

- **Rates per message ID.** Young, Olufowobi, Bloom and Zambreno (2019) showed that each ID's message rate stays nearly constant across driving modes, and raised an alert at twice the normal rate. [doi:10.1145/3309171.3309179](https://doi.org/10.1145/3309171.3309179)
- **A plug-in detector on a Raspberry Pi.** Blevins et al. (2021) compared four timing detectors on the ROAD dataset, found that simple message counting worked best, and ran it on a Raspberry Pi 3B+ attached to a car's OBD-II port. [doi:10.14722/autosec.2021.23013](https://doi.org/10.14722/autosec.2021.23013), [arXiv:2101.05781](https://arxiv.org/abs/2101.05781)
- **The risk of plug-in devices.** Wen, Chen and Lin (2020) tested 77 wireless OBD-II dongles and found at least two types of vulnerability in each. [USENIX Security 2020](https://www.usenix.org/conference/usenixsecurity20/presentation/wen)
- **Real CAN attacks.** Ken Tindell (2023) explains how thieves inject messages through a headlight connector to steal cars. [CAN injection: keyless car theft](https://kentindell.github.io/2023/04/03/can-injection/)
- **Learning per vehicle.** Lampe and Meng (2023) listed the IDs seen in normal traffic and treated any other as an attack. The rule raised no false alarms on the car it learned from, but flagged 28% to 99.5% of normal messages on a different car, so they concluded it must be retrained for each vehicle. [doi:10.1145/3627050.3627059](https://doi.org/10.1145/3627050.3627059)
- **IDs shared between models.** Buscemi et al. (2021) compared message definitions from 477 vehicle models of 28 manufacturers: most IDs appeared in more than one model, but only about half of the messages sharing an ID carried the same signals. [doi:10.1109/TVT.2021.3124550](https://doi.org/10.1109/TVT.2021.3124550)
- **Testing detectors at the OBD-II port.** A 2019 report for the US National Highway Traffic Safety Administration attached detectors at the OBD-II port of three 2015–2016 cars, and noted that the learning phase differs for every vehicle model. [DOT HS 812 708](https://rosap.ntl.bts.gov/view/dot/41006)
- **Gateways at the port.** Urquhart et al. (2019) found that the gateway of a Škoda Octavia vRS passed on only data that had been requested, so normal traffic could not be recorded at the port. [doi:10.1109/ACCESS.2019.2943837](https://doi.org/10.1109/ACCESS.2019.2943837)

What canwatch adds is an openly documented build that never transmits, alert thresholds set from normal driving alone at a stated false-alarm budget, evidence files for each alert, and an optional layer that learns the car's operating states.

It has limits that this earlier work makes clear. It is a monitor, not a defence: it records and reports, and cannot block a message. It does not alert when IDs fall silent, which an attack that takes over the bus may cause.

It has since been compared with re-implementations of the first two detectors on the same public recordings. With false alarms held to about 2 in every 1,000 seconds, it caught about 94% of attack time on four production vehicles, against about 89% (Young) and 88% (Blevins); on two further datasets all three did about equally well, and none reliably catches an impersonator. The equal-false-alarm settings were chosen after seeing the results, so treat this as a comparison of methods, not a promise for your car.

**One baseline for a model?** Tested on recorded drives from 139 cars of 12 models (comma.ai's commaCarSegments, with simulated injections), a baseline learned from about ten other cars of the same model kept false alarms at or below 2% for 117 of the cars, but caught fewer injections (88% against 97%). A baseline from one other car, or from another model of the same brand, mostly failed. This version still learns from recordings of the car it is fitted to.

## Files

| Path | What it is |
|---|---|
| `canwatch/model.py` | Detector core: learning, states, calibration, streaming detector |
| `canwatch/canwatch.py` | Command-line program: `record`, `build`, `watch` (live or `--replay`), LEDs, dashboard, evidence |
| `setup/install.sh` | Installs on Raspberry Pi OS |
| `setup/config.txt.snippet` | Device-tree lines for the HAT |
| `setup/can0-listen-only.sh` | Brings can0 up in listen-only mode and checks it |
| `setup/find-bitrate.sh` | Finds the car's bit rate without transmitting |
| `setup/canwatch.service` | systemd service that starts watching at boot |
| `setup/bench-test.sh`, `setup/vcan-test.sh` | Tests without a car |
| `tests/test_on_road.py` | Replays the ROAD dataset through the detector |
| `bill_of_materials.csv` | Full parts list |
| `figures/` | Wiring, software and bench-test illustrations (fig7: OBD-II pinout, fig8: Tesla connection) |
| `OBD_KIT.md`, `obd_connector_kit.csv` | OBD-II connector kit: parts, pinout per build, how to make the lead |
| `TESLA.md`, `tesla_kit.csv` | Using canwatch on a Tesla Model 3 or Model Y: where to connect, adapter harness, learning drives |
| `docs/Anomalies in in-vehicle networks - 8-slide talk.pptx` | 8-slide talk on the research for a general audience, with speaker notes |
| `experiments/` | The thesis experiments rebuilt (v1, v2, two-sided v2, state grammar, ANTLR4 grammars) and their per-capture results. Datasets are not included: download ROAD, can-train-and-test, SynCAN and GEM-CAN from their publishers. |

## Licence

MIT, see `LICENSE`.
