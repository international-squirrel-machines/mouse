# ISM Mouse

Optical USB mouse — RP2040, USB-C, EC11 scroll encoder, ISM 8-pad optical sensor.
Original International Squirrel Machines design (not QMK / not a third-party PCB clone).

Generate KiCad + fab: `python3 scripts/build_mouse.py`  
Target: **ERC 0 errors**, **DRC 0 errors** (`kicad-cli … --severity-error --exit-code-violations`).

Pin [`ism-kicad-library`](https://github.com/international-squirrel-machines/ism-kicad-library) (`75ca793` or newer) and symlink its checkout root as `common/`. Pin [`ism-hardware-build-tools`](https://github.com/international-squirrel-machines/ism-hardware-build-tools) (`3b97d05` or newer) and symlink its checkout root as `scripts/` (CI overlays the device-owned `build_mouse.py` for this flat layout).

The initial split preserves the device subtree and its generator history from
[`squirelworks/international-squirrel-machines@1e7f6c93`](https://github.com/squirelworks/international-squirrel-machines/tree/1e7f6c93bb9fa88a6060b67d5cb8532861da5914/mouse).

## Layout

| Block | Notes |
|-------|--------|
| MCU | RP2040 QFN-56 (`ISM:RP2040_KB`) |
| USB | GCT USB4105-class USB-C + USBLC6-2SC6 ESD |
| Power | AMS1117-3.3 from VBUS, 12 MHz crystal, W25Q128 QSPI flash |
| Input | 3× PTS645 (L/R/M), Alps EC11 encoder + switch |
| Sensor | `ISM_OpticalSensor` / `ISM_OpticalSensor_8pad` in `common/kicad/` |

Project-local lib tables in `kicad/` point at `${KIPRJMOD}/../common/kicad` for ISM libs and `${KICAD8_SYMBOL_DIR}` / `${KICAD8_FOOTPRINT_DIR}` for stock KiCad 8 libs.

## Fab ordering

1. `python3 scripts/build_mouse.py`
2. Upload `fab/ism-mouse-gerbers.zip` (4-layer gerbers + Excellon drill).
3. SMT: `fab/ism-mouse-cpl.csv` + `fab/BOM.csv` (LCSC where available).
4. Print `shell/mouse_case_*.stl` (STEP boxes also in `shell/`).

### Off-board BOM

- PTFE mouse feet
- M2×6 screws (4×)
- USB-C cable
- Optional: scroll-wheel cap for EC11

## Assembly

1. SMT: MCU, flash, crystal, LDO, ESD, passives, sensor, buttons.
2. THT: USB-C, EC11 encoder.
3. Seat PCB on shell posts; screw M2; clip top shell.
4. Align sensor window before final close.

## Flash

```bash
cd firmware
# requires PICO_SDK_PATH
mkdir -p build && cd build
cmake ..
make -j
# Hold BOOT, plug USB-C, copy ism_mouse.uf2 to RPI-RP2
```

VID/PID: **0x1209 / 0x0002** (pid.codes ISM allocation).

## Testing

1. Host sees “ISM Mouse” HID boot mouse.
2. Left / right / middle buttons click.
3. Encoder scrolls wheel; encoder switch = middle.
4. Optical motion (after sensor bring-up) moves cursor.

## Steve interface (firmware / host contract)

### USB

| Item | Value |
|------|-------|
| Connector | USB-C receptacle (UFP), CC1/CC2 = 5.1 kΩ to GND |
| Speed | Full-speed USB 2.0 |
| Class | HID boot mouse (`HID_ITF_PROTOCOL_MOUSE`) |
| Report | TinyUSB standard mouse report (buttons, X, Y, wheel) |
| VID/PID | `0x1209` / `0x0002` |
| Strings | Manufacturer `International Squirrel Machines`, Product `ISM Mouse` |

ESD: USBLC6-2SC6 on D+/D−. MCU pins: USB_DM = RP2040 pin 46, USB_DP = pin 47.

### GPIO pinout (RP2040)

| Signal | GPIO | Direction |
|--------|------|-----------|
| BTN_L | GP0 | in, pull-up |
| BTN_R | GP1 | in, pull-up |
| BTN_M | GP2 | in, pull-up |
| ENC_A | GP3 | in, pull-up |
| ENC_B | GP4 | in, pull-up |
| ENC_SW | GP5 | in, pull-up |
| SENS_SCLK | GP6 | SPI0 SCK |
| SENS_MOSI | GP7 | SPI0 TX |
| SENS_MISO | GP8 | SPI0 RX |
| SENS_NCS | GP9 | out |
| SENS_MOTION | GP10 | in, pull-up (active low) |
| SENS_RESET | GP11 | out |

### Protocol

- HID boot-protocol mouse over TinyUSB (`tud_hid_mouse_report`).
- Buttons active-low to GND; firmware ORs ENC_SW into middle button.
- Buttons occupy bits 0 (left), 1 (right), and 2 (middle) in the HID report. The encoder switch shares the middle-button bit.
- Encoder: gray-code quadrature on ENC_A/ENC_B produces signed vertical wheel increments from transitions. No horizontal tilt or detent aggregation is implemented.
- The USB interrupt IN endpoint advertises a 1 ms polling interval. Firmware sends a fresh button report after USB mount or resume, then sends reports on input activity or a button-state change. Optical CPI is TBD pending sensor bring-up.
- Sensor: SPI0 @ 1 MHz; MOTION active-low; placeholder delta regs until ISM-OPT bring-up.

### Power

- VBUS 5 V from USB-C → AMS1117-3.3 → +3V3 for RP2040, flash, sensor, LED.
- Bulk 10 µF on +5V and +3V3; 100 nF cluster at MCU; crystal load 15 pF.
- Board size: 60 × 100 mm, 4 copper layers (GND stitch on In1, +3V3 on In2; no headless zone pour).
