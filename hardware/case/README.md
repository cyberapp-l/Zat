# Enclosures for the P1 LoRa boards

Parametric base and lid for the transmitter and receiver PCBs, built with Autodesk Fusion.
The case dimensions, standoffs, mounting holes and socket headroom follow the PCB layouts in
`hardware/transmitter` and `hardware/receiver`.

- `build_cases/build_cases.py`: the Fusion script. It builds one design per board, with `Base`
  and `Lid` components, and exports each as STL to `hardware/case/stl/`. It also adds a
  `Preview (not exported)` component with the board, sockets and DevKit, to check the fit.

## Holes

| Board | Hole | Wall | Size | Notes |
|-------|------|------|------|-------|
| Transmitter | RJ12 (P1) jack | right | y 22–36 mm, z 9 mm above and 1 mm below board top | Opening for the P1 cable plug |
| Transmitter | Antenna | bottom | Ø8 mm | Centred on the module's SMA, at the LR22 socket's middle pin |
| Receiver | ESP32 USB cable | right | y 15.4–31.4 mm, z 8–15.5 mm above board top | Centred on the socket rows, at the DevKit's USB end |
| Receiver | Antenna | bottom | Ø8 mm | Centred on the module's SMA, at the LR22 socket's middle pin |

The receiver's terminal J5 is not in the case. The ESP32's USB cable provides the power.

## Running it

1. In Fusion, open **Utilities > Scripts and Add-Ins > Scripts**, or use the Tools tab if your
   Fusion version has moved it.
2. Under **My Scripts**, select `build_cases`, then click **Run**.
3. Each board opens as a new design. Export the STL files from `stl/` to your slicer.

Edit the parameters at the top of the script to change wall thickness, headroom, the antenna
diameter, or the openings.

## Dimensions

| Case | Outer size (mm) | Inner headroom above board | Screws |
|------|-----------------|----------------------------|--------|
| Transmitter | 110 × 61 × 34.6 | 22 mm | 8 M3 self-tapping in the walls (wall centre) |
| Receiver | 91 × 61 × 34.6 | 22 mm | 6 M3 self-tapping in the walls (wall centre) |

Walls are 4 mm, the floor 2.5 mm. The board sits on four 6 mm standoffs at the PCB mounting
holes (4 mm from each corner), with M3 pilot holes. Screws that would fall next to a hole are
left out.

## Check before printing

1. **The Fusion script has not been run successfully yet.** The last error was in the antenna-hole
   cut, which I've rewritten. If it fails again, the message box shows the traceback.
2. **Preview fit.** Check that the DevKit and sockets in the `Preview` component sit clear of the
   walls and lid. The DevKit is modelled as a plain 50 × 28 × 1.6 mm block.
3. **Receiver USB hole.** It is centred on the socket rows. Check the position against your
   DevKit's USB port, which may be a different type or sit at a different height.
4. **Antenna hole.** 8 mm is for a bulkhead SMA or a cable gland. Change `ANTENNA_D` for your
   connector.
5. **Lid orientation.** The lid is modelled in its assembled position, with the lip pointing
   down. Print it flipped over.
