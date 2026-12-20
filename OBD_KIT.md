# OBD-II connector kit

Every canwatch build (Raspberry Pi, Adafruit Feather ESP32-S3 + CAN Pal, and Waveshare ESP32-S3-RS485-CAN) connects to the car through its OBD-II diagnostic socket. That is the 16-pin J1962 socket, usually under the dashboard on the driver's side. This page lists the parts for the lead and shows which pins each build uses. The parts list is in `obd_connector_kit.csv`.

The Raspberry Pi build is in [canwatch](https://github.com/mickvaites/canwatch); both ESP32 builds are in [canwatchesp32](https://github.com/mickvaites/canwatchesp32).

![OBD-II pinout and wiring per build](figures/fig7_obd_connector.png)

## Parts

| Item | Part | Needed for | Example UK supplier | Approx. price |
|---|---|---|---|---|
| K1 | OBD-II J1962 male plug to open-ended pigtail, about 1 m, 16 cores | All builds | Amazon UK, eBay UK, Copperhill | ~£10 |
| K2 | OBD-II male-to-female extension lead, 30–50 cm (optional) | All builds | Amazon UK, eBay UK | ~£6 |
| K3 | Inline mini (ATM) blade fuse holder | Waveshare only | Halfords, CPC Farnell, Amazon UK | ~£3 |
| K4 | Mini blade fuse, 1 A | Waveshare only | Halfords, CPC Farnell, Amazon UK | ~£2 |
| K5 | Bootlace ferrules 0.5 mm² | All builds | Any | ~£2 |
| K6 | Heat-shrink tubing, 3–6 mm | All builds | Any | ~£2 |
| K7 | PG7 cable gland or grommet | All builds | Any | ~£1 |
| K8 | Small cable ties | All builds | Any | ~£1 |

The kit costs about **£16** for the Pi or Feather build and about **£21** for the Waveshare build. K1 is already counted in each build's main parts list. Prices are estimates, so check them before ordering. You also need a multimeter with a continuity buzzer and a wire stripper.

Buy a pigtail with **all 16 cores**, not a "CAN only" lead with fewer wires. Some cheap leads leave out pin 5 or pin 16, and you can't tell which from the listing.

## Which pins each build uses

| OBD pin | Signal | Raspberry Pi (Waveshare CAN HAT) | Feather or Nano + CAN Pal | Waveshare ESP32-S3-RS485-CAN |
|---|---|---|---|---|
| 6 | CAN-High | CAN_0 H | CAN Pal H | CAN H |
| 14 | CAN-Low | CAN_0 L | CAN Pal L | CAN L |
| 5 | Signal ground | CAN_0 GND | CAN Pal GND | not needed (the CAN side is isolated and has no GND terminal) |
| 16 | +12 V, always live | not used | not used | V+ through the 1 A fuse |
| 4 | Chassis ground | not used | not used | power GND |
| all others | | insulate | insulate | insulate |

The Pi and Feather builds take their power from the car's 12 V accessory socket through a USB-C adapter. On most cars that socket switches off with the ignition, so these builds can't flatten the battery. The Waveshare board takes 7–36 V directly, so it runs from OBD pins 16 and 4 and needs nothing else.

## Making the lead

1. **Identify the cores.** The colours differ from one lead to the next, so don't trust a colour chart. Set the meter to continuity, put one probe on a pin in the plug's face (the pin numbers are moulded beside them) and touch the other probe to each bare core until it beeps. Label the cores for pins 6, 14 and 5, and also 16 and 4 for the Waveshare, with masking tape.
2. **Insulate the rest.** Cut every unused core to a different length so that bare ends can't touch, and cover each one with heat-shrink. Some of them are live or carry other buses.
3. **Fit ferrules** to the cores you use and crimp them.
4. **Waveshare only: fit the fuse.** Put the inline fuse holder in the pin 16 core, as close to the plug as you can, and fit a 1 A fuse. Then check with the meter that pin 16 reaches the board's V+ terminal only through the fuse, and that pin 16 and pin 4 are not shorted.
5. **Connect** the ferruled cores to the build's screw terminals as in the table. Make sure the termination switch or jumper is **OFF**: the car's bus is already terminated.
6. Pass the lead through the gland, tie it clear of the pedals and the steering column, and plug it in with the ignition off.

## Before you plug in

- **Pin 16 is live all the time.** Anything powered from it keeps drawing current when the car is parked. The Waveshare build draws well under 0.2 A, but over a few days that can still flatten a small battery. Unplug it if the car will stand for more than a day or two. Never connect pin 16 to the Pi HAT or the CAN Pal.
- **The gateway.** Many cars from about 2018 onward, and some earlier ones, put the OBD-II socket behind a security gateway that only passes diagnostic traffic. In 87 of 108 recorded drives where the port was confirmed connected, it showed no live traffic; only some Honda Civics and CR-Vs showed everything. If the box sees no frames with the ignition on, that is the likely reason, and it would need to be connected to a bus behind the gateway instead. That is a bigger job and is not covered here.
- **Listen-only.** The Pi and the Feather + CAN Pal builds are listen-only in both software and hardware. The Waveshare board is listen-only in software only (see its section in the README), so check its settings before you plug it into a car you care about.
- **Permission.** Use it only on a vehicle you own or have permission to instrument, and do the first sessions parked or on private ground.
