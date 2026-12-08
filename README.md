# Pairwise XDP isolation in Lean

Run `lake build` to check the model, proofs, and examples with the pinned Lean toolchain. The project uses Lean's standard library.

Define two programs with the constructors of `Xdp.Program`. Evaluate `Xdp.checkIsolation p q` to compare their accesses. A proof of `checkIsolation p q = .verified` yields `Isolated p q` via `checkIsolation_sound`. See [the checked examples](Examples.lean) for a successful certificate and concrete counterexamples.

## What the theorem covers

The inputs are finite, hand-encoded XDP program models. The theorem applies to their Lean execution semantics. Applying a result to deployed bytecode would require validating its translation and the identities of shared maps. Scalar expressions support natural-number addition and explicit 32-bit and 64-bit eBPF arithmetic. Packet operations use byte offsets and little-endian values. The model provides a private register file, private scalar stack slots, and a single current map-value pointer. It omits loops, pointer arithmetic on map values, XDP verdict interactions, and shared kernel-internal state.

Each program's footprint ranges over all initial packet contents, lengths, map contents, and private scalar values, with no initial map-value pointer. A location is one packet byte or one key in a particular map. Lookup observes membership even on a miss. The modeled unconditional put writes an entry. Erase observes membership and writes on success. Dereference checks membership and accesses the entry selected by the saved pointer. Out-of-bounds packet operations stop the trace, preserving earlier accesses.

The checker propagates known scalar values, explores both sides of unknown conditions, and conservatively summarizes unknown addresses within their packet or map. It returns `verified` when the summaries have no common location involving a write. A `possibleConflict` can be an overapproximation. A reachable or possibly reachable `unsupported` instruction yields `unknown`. Each program can witness an access on a different input, as the protocol example illustrates.

## Compiled fixtures

Run `python3 tests/xdp/verify.py` to compile nine C functions to eBPF and check all 36 distinct pairs across the fixture groups. The runner needs Python 3.9+, Clang, BPF-enabled LLVM tools, and the pinned Lean toolchain. Set `CLANG`, `LLC`, and `LLVM_OBJDUMP` to select specific binaries. Each group has its own generated LLVM IR, ELF object, and disassembly under `.lake/xdp/`. The combined Lean suite is `.lake/xdp/CompiledFixtures.lean`.

The C fixtures in `tests/xdp/` are grouped by behavior. `packet_offsets/` contains fixed-offset reads and writes, `computed_offsets/` contains the constant-propagation case, and `map_accesses/` contains the programs sharing the counters map. The `translator/` directory holds the packet translator and its instruction-level tests. Run `lake build` followed by `python3 tests/xdp/translator/test_packet.py` to check rejected instructions, register reuse, and narrow stack accesses.

The packet translator tracks register types, preserves scalar moves, additions, subtractions and aligned stack spills/reloads, and checks branches to the common XDP_PASS return. Each packet access must use the same computed pointer terms as its bounds guard, with the displacement adjusted for access width. Lean propagates constants through the emitted operations. For example, the `computed12` C fixture adds two volatile locals initialized to 8 and 4. The suite varies the two reloads in copies of its disassembly and checks the resulting Lean traces, so folding the address to a literal would fail the test. Lean proves its read conflicts with `write12` and is isolated from `write13`. Unknown scalar offsets cover every packet byte.

The map fixtures still require a complete instruction match, including the helper call and relocation. Translation stops on unsupported code. The translator assumes valid eBPF packet pointers and the fixture context layout. Lean checks the models, isolation proofs, and conflict witnesses. The lowering from disassembly is trusted. Running the suite requires no kernel attachment.
