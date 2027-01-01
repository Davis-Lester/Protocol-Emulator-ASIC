# Verification

[Results by build](../docs/COMPETITION.md#evidence-by-revision) · [Test records](../docs/evidence/README.md)

Run `python scripts/workflow.py test-model` from the repository root. This discovers the Python tests here. They cover instruction encoding, cycle counts, pin ownership, FIFO behavior, packet recovery, timing studies and program-specific checks. Some compare earlier designs, so the total includes more than tests of the current chip.

For a short demonstration, [run the three offline examples](../docs/SETUP.md#try-a-larger-example). To compare the model with actual RTL, use the [pin bench](../test/README.md). With [Icarus on PATH](../docs/TECH_STACK.md#simulate-the-rtl), `python -B scripts/questa_reprogram.py --icarus` runs the [45/47-word comparison](../docs/evidence/REPROGRAM_REGRESSION.md) on one instance.

The [gate replay](../docs/evidence/PROTOCOL_SWAP.md#functional-gate-level-replay) needs the archived netlist and matching cell models. The software suite alone cannot establish routed timing or electrical performance.
