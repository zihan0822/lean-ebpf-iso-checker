# Pairwise XDP isolation in Lean

Run `lake build` to check the model, proofs, and examples with the pinned Lean toolchain. The project uses Lean's standard library.

Define two programs with the constructors of `Xdp.Program`. Evaluate `Xdp.checkIsolation p q` to compare their accesses. A proof of `checkIsolation p q = .verified` yields `Isolated p q` via `checkIsolation_sound`. See [the checked examples](Examples.lean) for a successful certificate and concrete counterexamples.

## What the theorem covers

The inputs are finite XDP program models, including decoded packet instruction streams. The theorem applies to their Lean execution semantics. Applying a result to deployed bytecode would require validating its translation and the identities of shared maps. Scalar expressions support natural-number addition and explicit 32-bit and 64-bit eBPF arithmetic. Packet operations use byte offsets and little-endian values. The model provides a private register file, private scalar stack slots, and a single current map-value pointer. It omits loops, pointer arithmetic on map values, XDP verdict interactions, and shared kernel-internal state.

Each program's footprint ranges over all initial packet contents, lengths, map contents, and private scalar values, with no initial map-value pointer. A location is one packet byte or one key in a particular map. Lookup observes membership even on a miss. The modeled unconditional put writes an entry. Erase observes membership and writes on success. Dereference checks membership and accesses the entry selected by the saved pointer. Out-of-bounds packet operations stop the trace, preserving earlier accesses.

The checker propagates known scalar values, explores both sides of unknown conditions, and conservatively summarizes unknown addresses within their packet or map. It returns `verified` when the summaries have no common location involving a write. A `possibleConflict` can be an overapproximation. A reachable or possibly reachable `unsupported` instruction yields `unknown`. Each program can witness an access on a different input, as the protocol example illustrates.

## Compiled fixtures

Run `python3 tests/xdp/verify.py` to compile ten C functions to eBPF and check all 45 distinct pairs across the fixture groups. The runner needs Python 3.9+, Clang, BPF-enabled LLVM tools, and the pinned Lean toolchain. Set `CLANG`, `LLC`, and `LLVM_OBJDUMP` to select specific binaries. Each group has its own generated LLVM IR, ELF object, and disassembly under `.lake/xdp/`. The combined Lean suite is `.lake/xdp/CompiledFixtures.lean`.

The C fixtures in `tests/xdp/` are grouped by behavior. `packet_offsets/` contains fixed-offset reads and writes, `computed_offsets/` contains the constant-propagation case, and `map_accesses/` contains the programs sharing the counters map. The `translator/` directory holds the packet translator and its instruction-level tests. Run `lake build` followed by `python3 tests/xdp/translator/test_packet.py` to check rejected instructions, register reuse, and narrow stack accesses.

For packet fixtures, Python decodes disassembly into `Program.packetCode`. Each instruction retains its PC, register operands, width, and immediate or branch target. Lean starts with a context pointer in register 1 and a frame pointer in register 10. It tracks register copies, packet pointers and their offsets, packet-end pointers, scalar arithmetic, and aligned scalar stack spills and reloads. Scalar snapshots are named by their defining instruction, so reusing a register cannot change an earlier pointer or stack value.

Packet programs support forward conditional jumps, unconditional jumps, shared tails, and multiple exits. Targets must be later instruction boundaries. Scalar comparisons support equality and unsigned ordering at 32 or 64 bits. A known condition selects one successor. For an unknown condition, the summarizer follows both successors with separate register, stack, and bounds facts and concatenates the access summaries. A reachable unsupported operation yields an unknown verdict. Many successive unknown branches can require exponentially many paths.

Scalar operations support 32-bit and 64-bit `ADD`, `SUB`, `MUL`, `AND`, `OR`, `XOR`, `LSH`, and logical `RSH` with register or immediate operands. Shift counts use the low 5 or 6 bits respectively. Packet pointers allow only 64-bit addition and subtraction of scalars. A mask on an unknown scalar still yields an unknown value.

Packet loads and stores support widths of 1, 2, 4, and 8 bytes. Stores take a scalar register or an immediate. An immediate is a signed 32-bit field, sign-extended for an 8-byte store and truncated to the store size for narrower stores. The frame supports aligned 4- and 8-byte scalar stores and reloads.

Packet bounds comparisons can jump on either success or failure. Only the in-bounds edge establishes the checked end offset. A packet access consumes an exact matching bound, including for symbolic offsets. The concrete trace follows the actual packet length and scalar values. In the `branches/` fixture, an input byte selects offset 3 or 5. The shared load is analyzed with each value, so the summary records reads at bytes 0, 3, and 5.

The `computed12` fixture adds two volatile locals initialized to 8 and 4. The suite varies the two reloads in copies of the disassembly and checks the resulting Lean traces. Lean proves its read conflicts with `write12` and is isolated from `write13`.

The map fixtures use a complete instruction match, including the helper call and relocation. Python remains trusted for disassembly decoding, section and map identities, and map fixture lowering. The soundness theorem relates the summary to the concrete trace of the Lean model. The packet interpreters share the modeled instruction and pointer rules, including the fixture context layout. Running the suite requires no kernel attachment.
