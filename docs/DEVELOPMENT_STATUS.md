# CNC Lathe CAD/CAM 0.3.1

The 73 toolbar actions have command-specific graphical and functional coverage. The approved interface and icon library remain the baseline.

The CAD kernel supports Boolean regions with straight, elliptical and cubic Bézier edges, including shared spans and holes. Intersection parameters are refined on the native primitives and the result is reassembled into closed wires. Project schema 5 adds machining setup, stock, tools and operations and reads schemas 1–4. The desktop keeps the existing DXF and recovery workflows. v0.3.0 adds offline roughing, finishing and facing with playback and preliminary validation. See the [machining guide](V030_MACHINING.md) for scope and the spoke comparison. Machine-ready export remains restricted.

See the [test report](V022_TEST_REPORT.md), [toolbar compliance matrix](TOOLBAR_COMPLIANCE.md), and [artwork licenses](ARTWORK_LICENSES.md) for evidence and operating limits.

Version 0.3.1 adds grooving, offline threading, recess tracing and sequential sectional simulation. See the [current user guide](V031_MACHINING.md) and [regression report](V031_TEST_REPORT.md).
