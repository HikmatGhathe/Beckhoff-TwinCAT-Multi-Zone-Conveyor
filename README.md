# Multi-Zone Conveyor Routing and Sortation — Beckhoff TwinCAT 3

An industrial automation portfolio project implementing a three-zone conveyor, independent package tracking, barcode-based sorting and simulated pneumatic diverter control in IEC 61131-3 Structured Text. The software PLC and integrated HMI run locally in TwinCAT XAE; no physical PLC is required.

## Features
- Three independent conveyor zones, one package per zone, and an eight-request FIFO.
- Unique package IDs and route snapshots (A, B, Reject).
- Automatic or manual operation, START/STOP/RESET, motor jog and diverter control.
- Optional automatic feeding, mixed destinations, occupancy interlocks and transfer handshakes.
- Simulated jam, sensor failure, loading and transfer timeout diagnostics.
- Integrated TwinCAT visualization with live counters and package status.

## Architecture

```mermaid
flowchart TD
 HMI[Integrated ConveyorDashboard] <--> IO[GVL_IO]
 IO <--> MAIN[MAIN — 10 ms PLC cycle]
 MAIN --> Z[FB_ZoneControl — 3 instances]
 MAIN --> B[FB_BarcodeRouter]
 MAIN --> D[FB_DiverterControl]
 MAIN --> S[FB_ConveyorSimulation — FIFO and zone phases]
 MAIN --> F[FB_Simulation — sensor and actuator feedback]
 S --> IO
 F --> IO
```

The simulator holds separate package IDs and barcodes for each occupied zone. Transfer pulses are consumed downstream-first and only when downstream occupancy permits. Sorting counts are incremented after simulated discharge. STOP pauses movement without losing package state. RESET clears the queue, packages, counters and injected faults.

## Run locally (Windows)

Target: TwinCAT 3 XAE build 4024.79, local software PLC. Install the required TwinCAT PLC and visualization libraries via the TwinCAT Library Repository. Cached vendor binaries and generated runtime artifacts are intentionally excluded from version control.

1. Clone the repository or download its source ZIP.
2. Open `ConveyorRouting.sln` in TcXaeShell.
3. Restart TwinCAT in Config Mode, resolve any missing library references and rebuild the solution.
4. Activate Configuration for `<Local>`, leave autostart unchecked and confirm Run Mode.
5. PLC → Login → Start.
6. Open PLC → ConveyorPLC → ConveyorPLC Project → VISUs → ConveyorDashboard.

The project uses integrated visualization only. Do not add a standalone VISU_TASK: an earlier configuration encountered a visualization-library page fault.

## Demonstration

Select RESET, AUTO, START. Then choose ROUTE A and ADD PACKAGE, ROUTE B and ADD PACKAGE, REJECT and ADD PACKAGE without waiting for discharge. Expected: three independently tracked packages and eventually one count at each destination.

For continuous feed, open GVL_IO online, prepare and write values (Ctrl+F7, not Force Values):

| Variable | Value |
|---|---|
| g_xSimAutoFeed | TRUE |
| g_xSimAutoMix | TRUE |
| g_tSimAutoFeedInterval | T#250MS |

Automatic feeding cycles A/B/Reject. The interval is a delay when infeed is available, not a guaranteed throughput rate. Set g_xSimAutoFeed to FALSE to drain the existing packages. The travel increment is 10 ms, matching the PLC task.

### Fault tests

- STOP/START: pause and resume the same package.
- JAM TOGGLE: accumulate packages without overwriting an occupied zone; clear to resume.
- SENSOR FAIL: mask simulated sensors and exercise loading/transfer timeouts.
- RESET: clear faults, packages and counters.
- Manual mode: enter with an empty belt and queue, then jog the individual motors.

### Validation

The original multi-package release passed seven offline scan-model tests: mixed routing with three active packages, automatic feed, stop/resume, jam recovery, sensor timeout/reset, FIFO overflow and manual jog. The test interpreter is not a full IEC compiler. Actual compilation, HMI interaction and runtime behavior of this release still require verification on Windows.

This is an educational software simulation, not production PLC software or a safety-certified control system. Emergency and fault simulations must not be used as physical machinery safety functions.

See READ_ME_FIRST.txt for detailed instructions and TEST_RESULTS.txt for the recorded offline checks once the project source is present.
