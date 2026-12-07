CONVEYOR ROUTING — MULTI-PACKAGE SIMULATION
TwinCAT 3 XAE build 4024.79 / local software PLC, no physical I/O

INSTALL
1. Keep the integrated version and original project as backups. Extract this ZIP into a new folder.
2. Close/log out of the old solution. Open ConveyorRouting.sln in the new folder.
3. TwinCAT > Restart TwinCAT (Config Mode). Build > Rebuild Solution.
4. TwinCAT > Activate Configuration; target <Local>; leave Autostart unchecked;
   confirm Run Mode. PLC > Login (download if asked), then PLC > Start.
5. Open PLC > ConveyorPLC > ConveyorPLC Project > VISUs > ConveyorDashboard.
   Do not add a separate VISU_TASK. The integrated configuration and visualization
   XML are unchanged from the previously working copy.

TEST 1 — THREE DIFFERENT BOXES
In the online dashboard select RESET, AUTO, START. Select ROUTE A, ADD PACKAGE;
then ROUTE B, ADD PACKAGE; then REJECT, ADD PACKAGE. Do not wait between packages.
Each ADD queues a distinct package and snapshots its route at request time.
Each zone can hold one moving/waiting box. Up to eight additional requests can
wait in the infeed queue. Boxes enter zone 1 as soon as it can receive them.
Expected: up to three boxes on screen at once; after about 16–20 seconds,
SORTED A = 1, SORTED B = 1, REJECTED = 1. Route changes do not change old boxes.

TEST 2 — CONTINUOUS AUTOMATIC FEED
In GVLs > GVL_IO (Online), prepare g_xSimAutoFeed = TRUE and choose PLC > Write
Values (Ctrl+F7). Do not use Force Values. Start the system in AUTO.
Default g_xSimAutoMix = TRUE cycles A, B, Reject for successive automatic requests.
Default g_tSimAutoFeedInterval = T#250MS (delay from available infeed, not a
fixed box rate; each zone requires 3 seconds travel). Change the TIME online
if desired. Set g_xSimAutoMix = FALSE to use the current route selector instead.
Set g_xSimAutoFeed = FALSE to stop generating new boxes; existing boxes drain.
Automatic feed is deliberately OFF by default so manual testing stays predictable.

GVL ONLINE FALLBACK IF DASHBOARD BUTTONS DO NOT RESPOND
Use PLC > Write Values, not Force Values. One-shot simulation commands clear
themselves after the next PLC scan; seeing FALSE again is normal.
  g_xReset                 TRUE  clears packages, pending requests, faults, counters
  g_xSelectAutoButton      TRUE  select automatic mode
  g_xStart                 TRUE  start / resume
  g_xRouteAButton          TRUE  choose A for next manually added box
  g_xRouteBButton          TRUE  choose B for next manually added box
  g_xRouteRejectButton     TRUE  choose Reject for next manually added box
  g_xSimCreateObject       TRUE  enqueue one box (repeat after command clears)
  g_xStop                  TRUE  pause without losing packages
For jam and sensor fault, use g_xSimJamActive / g_xSimSensorFailureActive directly
(TRUE to inject, FALSE to clear), or tap the respective dashboard buttons.
For manual mode: stop/reset or let all packages drain first, then select MANUAL.
Set g_xManualZone1Run / 2Run / 3Run TRUE for jog, FALSE to stop. Set
 g_xManualDiverterRequest TRUE / FALSE for manual gate and choose route.
Manual mode selection via the button is blocked while packages are active or queued.

LIVE DIAGNOSTICS (GVL_IO)
  g_nSimActivePackages       0..3, boxes physically represented on belt
  g_nSimPendingPackages      0..8, requests waiting for infeed
  g_uSimQueueFull            count of rejected requests when pending queue full
  g_aSimPackageId[1..3]      independent numeric IDs (0 = empty)
  g_aSimBarcode[1..3]        A/B/R barcode by zone (empty string = empty)
  g_sSimLastSortedBarcode    last package sorted
  g_xSimCanSelectManual      TRUE only when belt and queue are empty
  g_uSortedA/B/Reject        cumulative counters since RESET
Dashboard ROUTE shows NEXT A/B/REJECT or AUTO A/B/R. BARCODE shows the box in
zone 2. g_eSelectedRoute is the route decoded for the actual box in zone 3.

TEST 3 — ALARMS AND HANDSHAKES
Start with multiple boxes. JAM TOGGLE blocks zone-to-zone transfers and discharge;
boxes accumulate at exit sensors, but cannot overwrite occupied downstream zones.
Clear the jam to resume. SENSOR FAIL masks simulated entry/exit sensors; a
package in loading/travel triggers its existing 5 s / 15 s timeout, respectively.
RESET clears simulation packages, queue, faults, simulated jam/sensor failure,
and counters; restart the conveyor afterward. STOP pauses progress, START resumes.
Automatic feed setting remains as selected across RESET, but no feed until START.

IMPLEMENTATION / VALIDATION
- Independent package phases and time accumulation per zone; downstream-first
  consumption of prior PLC scan transfer pulses; occupancy interlocks.
- Eight-slot FIFO; unique ID and barcode for each request; route at gate is decoded
  independently of the next-package selector; count on confirmed model discharge.
- Fixed travel increment T#10MS matches the configured 10 ms PLC cycle. If task
  cycle time is changed, update the increment in FB_ConveyorSimulation as well.
- Existing integrated-only visualization, libraries, project/task configuration,
  barcode router and diverter blocks preserved. No new standalone VISU_TASK.
- Offline tests execute the actual ST source in a limited Python scan interpreter
  (tests/check_scan_logic.py). It is not a full IEC compiler or TwinCAT runtime.
  Seven tests passed: mixed routes with 3 active, continuous feed, STOP/START,
  jam, sensor timeout/reset, FIFO overflow, manual motor jog. See TEST_RESULTS.txt.
- Actual TwinCAT compilation and HMI interaction still need to be verified on Windows.
  This is a simulation/training project, not validated for physical equipment.
