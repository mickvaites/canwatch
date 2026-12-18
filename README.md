# canwatch: a listen-only retrofit prototype of the v2 detector (thesis Section 9.3)

canwatch is a small box (Raspberry Pi version, or cheaper ESP32 versions in Sections 9 and 10) that plugs into a car's OBD-II port, listens to the CAN bus without ever transmitting, and raises an alert, naming the responsible message ID, when any ID starts arriving faster than it normally does in the car's current operating state. It is the v2 per-ID rate detector of Chapter 6, rebuilt for a Raspberry Pi, with the operating-state recognition of Section 7.3 as an optional layer.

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

**Before you start.** Use a car you own or have permission to instrument, and do the first sessions parked or on private ground. Many newer cars put the OBD-II port behind a security gateway that only passes diagnostic traffic (Section 2.1: on a car like the Peugeot 208 the port carries only what the gateway forwards). If `find-bitrate.sh` shows no traffic with the ignition on, that is the likely reason, and the box would need to be wired to a bus behind the gateway, which is a bigger step. For a **Tesla Model 3 or Model Y**, see [TESLA.md](TESLA.md): the box plugs into the vehicle bus behind the rear of the centre console through an off-the-shelf adapter harness, with no code changes. A plug-in device is itself an attack surface: this one has no transmit path, but keep its SSH password strong and its Wi-Fi off the internet.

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

Once the model is learned, watching needs only the arrays in `model.json`: about 100 IDs × (median, spread) as 16-bit integers, plus a lookup from ID to index. That fits easily in an STM32 or ESP32 with a built-in CAN controller (ESP32 "TWAI" has a listen-only mode) and a transceiver such as the SN65HVD230. The learning and building would stay on a laptop; the microcontroller would only count, compare and raise an alert. This is the production path Section 9.3 points to; Section 9 below is a first version of it, built on an Adafruit Feather ESP32-S3.

## 9. ESP32 option (Adafruit Feather ESP32-S3)

This is a cheaper, smaller build of the same detector: about £63 instead of £145. It runs the v2 detector only, with no state layer and no evidence files, and it needs a laptop for the learning drives. It is the microcontroller route Section 9.3 mentions, and a step towards a production device. The same code is also published on its own as [canwatchesp32](https://github.com/mickvaites/canwatchesp32).

### Why these parts

The **Adafruit Feather ESP32-S3** (4 MB flash, 2 MB PSRAM; Adafruit 5477) has a CAN controller built into its chip. Espressif call it TWAI, and it has a listen-only mode. The board also has Wi-Fi, a NeoPixel status LED and USB-C, and it programs from the normal Arduino IDE. The **Adafruit CAN Pal** (TJA1051T/3; Adafruit 5708) is a 3.3 V CAN transceiver with a **silent pin**. Tied to 3.3 V, that pin switches the transmitter off in hardware. So this version is listen-only twice over: the software setting and the wiring each prevent transmission. The CAN Pal also has a termination switch, which must be OFF in the car. Both parts come from Pimoroni.

The same sketch still builds for an **Arduino Nano ESP32**. It picks that board's pins automatically (D8 and D9) and uses its RGB LED. The stripboard layout below is for the Feather.

### Bill of materials

The full list is in [`esp32/bill_of_materials_esp32.csv`](esp32/bill_of_materials_esp32.csv). Prices are typical, including VAT; check them at Pimoroni when you order.

| # | Part | Qty | Price |
|---|---|---|---|
| 1 | Adafruit Feather ESP32-S3, 4 MB flash + 2 MB PSRAM (Adafruit 5477), Pimoroni | 1 | ~£17 |
| 2 | Adafruit CAN Pal, TJA1051T/3 (Adafruit 5708), Pimoroni | 1 | ~£4 |
| 3 | Feather female header kit, 12-pin + 16-pin (Adafruit 2886), Pimoroni | 1 | ~£1 |
| 4 | Stripboard (Veroboard), 2.54 mm, at least 26 holes × 20 strips | 1 | ~£4 |
| 5 | Solid insulated link wire | 1 | ~£2 |
| 6 | OBD-II male to open-ended pigtail, about 1 m | 1 | ~£10 |
| 7 | 12 V car socket to USB-C adapter | 1 | ~£12 |
| 8 | USB-C data cable, 1 m | 1 | ~£5 |
| 9 | Small enclosure + cable gland | 1 | ~£6 |
| 10 | Ferrules and heat-shrink | 1 | ~£2 |
| | **Total** | | **about £63** |

### Wiring

![ESP32 wiring](figures/fig4_esp32_wiring.png)

| From | To |
|---|---|
| CAN Pal Vcc | Feather 3V |
| CAN Pal **SLNT** | Feather **3V** (silent: transmitter off) |
| CAN Pal GND | Feather GND |
| CAN Pal RX | Feather pin 6 (GPIO6) |
| CAN Pal TX | Feather pin 5 (GPIO5) |
| CAN Pal terminal H | OBD pin 6 (CAN-High) |
| CAN Pal terminal L | OBD pin 14 (CAN-Low) |
| CAN Pal terminal GND | OBD pin 5 (signal ground) |
| CAN Pal termination switch | **OFF** |
| OBD pin 16 (+12 V) and all other wires | not connected, insulated |

### Building it on stripboard

![Stripboard layout](figures/fig5_stripboard.png)

The layout uses a piece of 2.54 mm stripboard (Veroboard) 26 holes wide and 20 strips high, with the strips running left to right. The Feather plugs into the 16-way and 12-way female headers, so it can be removed. The CAN Pal sits on its own 7-way male header, turned so the header runs down column Q and the screw terminal faces outwards.

1. **Check the pin labels.** The drawing shows the Feather from the top with its USB socket at the top. Its long 16-pin side is on the left, reading RST, 3V, NC, GND, A0–A5, SCK, MO, MI, RX, TX, DB. Its short 12-pin side is on the right, level with the bottom twelve, reading BAT, EN, USB, 13, 12, 11, 10, 9, 6, 5, SCL, SDA. The CAN Pal header, with its screw terminal pointing right, reads Vcc, GND, RX, TX, SLNT, CANH, CANL from top to bottom. Compare both with the silkscreen on your boards before cutting.
2. **Cut the strips** on the copper side, with a spot-face cutter or a 3.5 mm drill bit turned by hand. The right-hand drawing shows the copper side, mirrored:
   - column **G**, rows 5 to 16 (between the Feather's two rows of pins)
   - column **M**, rows 11, 12, 15 and 16 (so pins 10, 9, SCL and SDA are not joined to the CAN Pal)
3. **Fit the three wire links** on the component side, using insulated solid wire:
   - **N2 to N11**: 3.3 V from the Feather's 3V row to the CAN Pal's Vcc row
   - **P11 to P15**: ties SLNT to 3.3 V, which switches off the transmitter
   - **O4 to O12**: joins the CAN Pal's GND to the Feather's GND row
4. **Solder the headers**: the 16-way female header in column C, rows 1 to 16; the 12-way in column K, rows 5 to 16; and the CAN Pal's 7-way header in column Q, rows 11 to 17.
5. **Check with a meter before fitting the boards.**
   - These pairs should read as connected: C2 and Q11 (3V to Vcc), Q15 and Q11 (SLNT to Vcc), C4 and Q12 (GND), K13 and Q13 (pin 6 to RX), K14 and Q14 (pin 5 to TX).
   - These pairs should read as open: C13 and K13, K11 and Q11, K15 and Q15, Q11 and Q12, and every pair of neighbouring rows.
6. Fit the Feather and the CAN Pal. Set the CAN Pal's **termination switch to OFF**, and wire the OBD pigtail to its screw terminal: pin 14 to L, pin 5 to GND, pin 6 to H.

Rows 13 and 14 are left uncut, so the copper strips themselves join the CAN Pal's RX to pin 6 and its TX to pin 5, matching `config.h`.

### Software

1. Install the **Arduino IDE 2**. In Boards Manager, install **esp32 by Espressif Systems** (tested with 3.3.9), then select **Tools → Board → esp32 → Adafruit Feather ESP32-S3 2MB PSRAM**.
2. Open `esp32/canwatch_esp32/canwatch_esp32.ino`. In `config.h`, set `CW_BITRATE` (500000 for most cars) and change `CW_WIFI_PASSWORD`. Upload. With no model loaded, the sketch starts in **record** mode and the NeoPixel shows blue. If the upload doesn't start, hold BOOT, tap RESET and let go of BOOT, then upload again.
3. **Learning drives.** Plug the Feather into a laptop, which also powers it. Record each operating state: ignition on, cold start, idle, urban, motorway, parking, and night or rain. Then record one separate ordinary drive of 30 minutes or more, tagged `calibrate`, which sets the threshold:
   ```
   pip install pyserial numpy
   python3 esp32/tools/serial_record.py --port /dev/cu.usbmodem101 --tag idle --minutes 10
   ```
   On Windows the port looks like `--port COM5`; the Arduino IDE shows its name. Close the Arduino Serial Monitor first, because only one program can use the port.
4. **Build the model on the laptop**, then turn it into a header file for the sketch:
   ```
   python3 canwatch/canwatch.py build --learn 'learn/*.log' --calibrate 'learn/calibrate__*.log' --no-states -o model.json
   python3 esp32/tools/export_model_h.py model.json > esp32/canwatch_esp32/model.h
   ```
5. **Upload the sketch again.** It now starts in **watch** mode:
   - The NeoPixel blinks green while it watches and flashes red for 10 s after an alert.
   - Alerts are printed over USB as JSON lines, for example `ALERT {"top_id":"0D0","reason":"ID 0D0 sent 200 frames in 1 s (normally 100)",...}`.
   - The status page is on the Wi-Fi network `canwatch`, at `http://192.168.4.1/`. It also shows the controller's count of missed frames, which should stay at 0.
   - In the Serial Monitor, type `record`, `watch` or `status`.

### How it was checked

- The detector is plain C++ in `esp32/canwatch_esp32/canwatch_core.h`. `esp32/tests/compare_with_python.py` compiles that same file on a PC and runs it beside the Python detector on synthetic traffic. The traffic covers normal driving, a 60 frames/s injection, a flood, a never-seen ID and a slow 4 frames/s injection. **All 599 one-second windows matched**: same score, same named ID and same alert decision. The Python detector itself reproduces the thesis results on ROAD (Section 7).
- The sketch compiles with esp32 core 3.3.9 for the Adafruit Feather ESP32-S3 2MB PSRAM (34% of flash and 24% of RAM with a 120-ID model). It also compiles for the Arduino Nano ESP32.
- It has **not been run on a physical board yet**. For a bench test, connect the CAN Pal's H, L and GND to a bus where another node acknowledges frames, then replay a recorded capture with `canplayer`. The Pi build's two linked channels (Section 5) can serve as that bus. A listen-only node never acknowledges, so it can't be the only receiver.

## 10. ESP32 option 2 (Waveshare ESP32-S3-RS485-CAN, no soldering)

This is a second ESP32 build that needs **no soldering**. The Waveshare ESP32-S3-RS485-CAN is a ready-made board in a small rail-mount case. It has an ESP32-S3 (16 MB flash, 8 MB PSRAM), an isolated CAN transceiver on screw terminals, and a power input that takes 7–36 V. So one OBD-II lead provides both the CAN connection and the power. It runs the same sketch as the Feather build and costs about £38. The Feather build is still the main ESP32 option, because it is listen-only in hardware as well as software.

![Waveshare ESP32-S3-RS485-CAN wiring](figures/fig6_waveshare_wiring.png)

### What is different from the Feather build

- **Listen-only in software only.** The sketch puts the ESP32's CAN controller in listen-only mode, as on the Feather. In that mode it sends no frames, no acknowledgements and no error frames. But Waveshare's documentation shows no way to hold the transceiver's transmitter off in hardware, as the CAN Pal's silent pin does. A software fault or the wrong sketch could therefore transmit. Upload only this sketch, and check the startup banner over USB before you plug it into a car.
- **No status LED** that the sketch can drive. Use the Wi-Fi status page or the USB output instead.
- **Termination jumper.** The board has a 120 Ω termination jumper for CAN. It must **not be fitted** (it isn't, as delivered). The car's bus is already terminated.
- **Power from the OBD socket.** OBD pin 16 is +12 V and is live even with the ignition off, so the board keeps running when the car is parked. Fit a 1 A inline fuse in that wire, and unplug the lead if the car will stand for more than a day or two.
- **No CAN ground wire.** The CAN side is isolated, so OBD pin 5 isn't needed. The power ground goes to OBD pin 4.

### Bill of materials

| # | Part | Qty | Approx. price |
|---|---|---|---|
| 1 | Waveshare ESP32-S3-RS485-CAN (Waveshare direct or Amazon UK) | 1 | ~£16 (US$18.99 list, plus shipping) |
| 2 | OBD-II male to open-ended pigtail, about 1 m, 16 cores | 1 | ~£10 |
| 3 | Inline mini blade fuse holder + 1 A fuse | 1 | ~£5 |
| 4 | Ferrules 0.5 mm² + heat-shrink | 1 | ~£2 |
| 5 | USB-C data cable, 1 m (laptop connection) | 1 | ~£5 |
| | **Total** | | **about £38** |

Prices are estimates. The full list is in `esp32/bill_of_materials_waveshare.csv`, and the OBD-II lead is described in [OBD_KIT.md](OBD_KIT.md).

### Wiring

| OBD-II pin | Waveshare terminal |
|---|---|
| 6 (CAN-High) | CAN H |
| 14 (CAN-Low) | CAN L |
| 16 (+12 V, always live) | V+ (power input), through the 1 A inline fuse |
| 4 (chassis ground) | GND (power input) |
| 5 and all other wires | not connected, insulated |

The ESP32-S3 reaches the CAN transceiver on **GPIO15 (TX)** and **GPIO16 (RX)**. The sketch selects these pins itself when the board is set to *ESP32S3 Dev Module* (see `config.h`).

### Software

Follow the Feather steps in Section 9, with these settings in **Tools**:

- **Board:** esp32 → ESP32S3 Dev Module
- **Flash Size:** 16MB (128Mb)
- **PSRAM:** OPI PSRAM
- **USB CDC On Boot:** Enabled (the board's USB-C goes straight to the ESP32-S3, and this setting sends the sketch's output there)
- **Partition Scheme:** 16M Flash (3MB APP/9.9MB FATFS). The default 1.2 MB app partition is too tight once a large model is compiled in.

To upload, hold **BOOT**, tap **RESET** and let go of BOOT, then upload. Press RESET again afterwards. The startup banner over USB should read `# canwatch_esp32 on Waveshare ESP32-S3-RS485-CAN: ... listen-only`. The learning drives, `serial_record.py`, `export_model_h.py` and the Wi-Fi status page all work exactly as on the Feather.

### How it was checked

The sketch compiles with esp32 core 3.3.9 for the ESP32S3 Dev Module with the settings above: 29% of the 3 MB app partition and 14% of RAM. The CAN pins (GPIO15 TX, GPIO16 RX) come from Waveshare's published pin table, as quoted in several open-source projects that use the board. It has **not been run on a physical board yet**.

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
| `figures/` | Wiring, software and bench-test illustrations (fig4: Feather wiring, fig5: Feather stripboard layout, fig6: Waveshare wiring, fig7: OBD-II pinout, fig8: Tesla connection) |
| `esp32/canwatch_esp32/` | Arduino sketch for the Feather ESP32-S3 (also builds for the Nano ESP32): `canwatch_core.h` (detector), `app.h` (CAN, LED, Wi-Fi), `config.h`, `model.h` |
| `esp32/tools/` | `export_model_h.py` (model.json to model.h), `serial_record.py` (record learning drives over USB) |
| `esp32/tests/` | C++ core test and comparison with the Python detector |
| `esp32/bill_of_materials_esp32.csv` | ESP32 parts list, Feather build |
| `esp32/bill_of_materials_waveshare.csv` | ESP32 parts list, Waveshare build |
| `OBD_KIT.md`, `obd_connector_kit.csv` | OBD-II connector kit: parts, pinout per build, how to make the lead |
| `TESLA.md`, `tesla_kit.csv` | Using canwatch on a Tesla Model 3 or Model Y: where to connect, adapter harness, learning drives |
| `experiments/` | The thesis experiments rebuilt (v1, v2, two-sided v2, state grammar, ANTLR4 grammars) and their per-capture results. Datasets are not included: download ROAD, can-train-and-test, SynCAN and GEM-CAN from their publishers. |

## Licence

MIT, see `LICENSE`.
