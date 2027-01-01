# Physical implementation

The [current layout](../docs/guides/layout.md) uses the IHP CMOS5L standard-cell library. The instruction store and byte buffer are implemented in logic. No separate custom memory macro is required. See the [flow configuration](../src/config.json) for the active physical inputs.
