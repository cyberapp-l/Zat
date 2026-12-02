# Hardware: PCBs for the P1 LoRa transmitter and receiver

Two 2-layer KiCad boards that take the ESP32 DevKit and the DX-LR22-900T22D module in sockets, so
both can be unplugged and replaced. The transmitter also has the RJ12 (P1) jack, its two 1 kΩ
resistors, and the electrolytic capacitors on the P1 5V and LoRa module power.

| Board | Folder | Size | Contents |
|-------|--------|------|----------|
| Transmitter | `transmitter/` | 100 × 50 mm | 2× ESP32 socket row, LR22 socket, RJ12 jack, 220 µF (LoRa power), 100 µF (P1 +5V), 2× 1 kΩ, 2× 100 nF |
| Receiver | `receiver/` | 80 × 50 mm | 2× ESP32 socket row, LR22 socket, 2-pin 5 V input terminal, 2× 100 nF |

Each folder has:

- `p1lora-*.kicad_pcb`: the layout (made with KiCad 10.0.8; open it directly in KiCad).
- `bom.csv`: the bill of materials. Supplier and manufacturer part numbers are blank; fill them in.
- `gerber/`: Gerber and Excellon drill files for ordering (signals and GND pour in 2 layers).

`tools/generate_pcb.py` rebuilds both boards and BOMs from scratch. Run it with KiCad's Python:

```
"C:/Program Files/KiCad/10.0/bin/python.exe" hardware/tools/generate_pcb.py hardware
```

Both boards pass the KiCad DRC with zero violations and zero unconnected items. The router is a
simple grid router, not a commercial autorouter. Its output was checked with the DRC, but the
layout is not hand-tuned, so review it before ordering.

## Wiring

The LR22 and ESP32 wiring follows the README's [Wiring](../README.md#wiring) table.

**ESP32 DevKit sockets (`J1` = one row, `J2` = the other row):**

| Net | ESP32 pin | Socket pad |
|-----|-----------|------------|
| +5V | VIN | `J1` 19 |
| GND | GND | `J1` 14, `J2` 1 and 7 |
| +3V3 *(transmitter only)* | 3V3 | `J1` 1 |
| LR_TXD (LR22 TXD → ESP RX) | GPIO26 | `J1` 10 |
| LR_RXD (LR22 RXD ← ESP TX) | GPIO27 | `J1` 11 |
| LR_AUX | GPIO25 | `J1` 9 |
| P1_DATA *(transmitter only)* | GPIO16 | `J2` 12 |

**LR22 socket (`J3`, pins 1–7, along x):** M0 (1), M1 (2), RXD (3), TXD (4), AUX (5), VCC (6), GND (7). This follows the silkscreen order on the module photo. The module lies flat on the socket with its body toward the bottom wall, so the SMA antenna exits through the bottom wall.
M0 and M1 are not connected, as the README requires.

**RJ12 P1 jack (`J4`, transmitter only):** pin 1 +5V, pin 2 Data Request (through `R1` 1 kΩ to
pin 1), pin 3 GND, pin 5 Data (`R2` 1 kΩ pull-up to 3V3, then GPIO16), pin 6 GND.

**Power.** `C1` (220 µF, 16 V) sits across the LR22 supply, and `C2` (100 µF, 16 V) across the
P1 +5V. Both are electrolytic with `+` on the +5V net. Each supply also has a 100 nF ceramic
decoupling capacitor (`C3` at the ESP VIN, `C4` at the LR22 VCC). On the receiver, the +5V net
is fed from `J5`, the 2-pin terminal (no electrolytic there, as requested for the transmitter only).

## Check these before ordering

The board was designed from the README and firmware, not from measured parts. These points come
from datasheets I did not have, so verify them first:

1. **ESP32 DevKit pinout and spacing.** The sockets assume the common 38-pin DevKit V1 layout
   (VIN, GPIO25/26/27 consecutive in the left row, GPIO16 in the right row) with 22.86 mm (0.9") between
   the two rows. Other vendors' DevKits differ. Compare the silkscreen of your board with the
   `ESP_ROW_A` / `ESP_ROW_B` lists in `tools/generate_pcb.py`, then regenerate or adjust.
2. **DX-LR22 pin order and count.** The LR22 socket is 1×7 in the order listed above. Check it
   against the module's silkscreen and datasheet. If the module has a different pin count or
   order, change the socket footprint and `LR22_PINS`.
3. **RJ12 footprint.** The jack is an Amphenol 54601-x06 right-angle footprint. Check its pin
   numbering against the datasheet of the jack you buy, and that pin 1 is +5V on the P1 cable.
4. **P1 current budget.** The transmitter runs the ESP32 and the LR22 from the meter's P1 +5V, and
   `config.h` sets the LR22 to 20 dBm. P1 +5V is often specified at 250 mA. Measure the current
   draw at your transmit power, and reduce it if it is too high (see `LR22_POWER_DBM`).
5. **Receiver power.** The board's +5V net feeds the DevKit's VIN pin and the LR22 VCC, and is
   supplied through `J5`. The board does not connect the DevKit's USB 5V pin, so USB only programs
   the DevKit and does not power the LR22. Use a 5 V supply on `J5`.

## Not included

- **Schematic.** The netlist exists only in the board's pads. Draw the schematic in KiCad from the
  tables above if you want one.
- **Enclosure, RJ12 cable, antenna.** Leave the antenna area clear: the layout keeps copper out of
  the gap between the two ESP rows, where the DevKit's antenna sits.
- **Part numbers.** Fill in `bom.csv` with the parts you choose.
