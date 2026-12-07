# Pairwise XDP isolation in Lean

Run `lake build` to check the model, proofs, and examples with the pinned Lean toolchain. The project uses Lean's standard library.

Define two programs with the constructors of `Xdp.Program`. Evaluate `Xdp.checkIsolation p q` to compare their accesses. A proof of `checkIsolation p q = .verified` yields `Isolated p q` via `checkIsolation_sound`. See [the checked examples](Examples.lean) for a successful certificate and concrete counterexamples.

## What the theorem covers

The inputs are finite, hand-encoded XDP program models. The theorem applies to their Lean execution semantics. Applying a result to deployed bytecode would require validating its translation and the identities of shared maps. Scalar expressions use natural-number arithmetic. Packet operations use byte offsets and little-endian values. The model provides a private register file, private scalar stack slots, and a single current map-value pointer. It omits loops, pointer arithmetic on map values, XDP verdict interactions, and shared kernel-internal state.

Each program's footprint ranges over all initial packet contents, lengths, map contents, and private scalar values, with no initial map-value pointer. A location is one packet byte or one key in a particular map. Lookup observes membership even on a miss. The modeled unconditional put writes an entry. Erase observes membership and writes on success. Dereference checks membership and accesses the entry selected by the saved pointer. Out-of-bounds packet operations stop the trace, preserving earlier accesses.

The checker propagates known scalar values, explores both sides of unknown conditions, and conservatively summarizes unknown addresses within their packet or map. It returns `verified` when the summaries have no common location involving a write. A `possibleConflict` can be an overapproximation. A reachable or possibly reachable `unsupported` instruction yields `unknown`. Each program can witness an access on a different input, as the protocol example illustrates.

## Compiled C fixtures

Run `python3 tests/xdp/verify.py` to compile seven XDP functions and check all 21 distinct pairs. The runner needs Python 3.9+, Clang, BPF-enabled LLVM tools, and the pinned Lean toolchain. Set `CLANG`, `LLC`, and `LLVM_OBJDUMP` to select specific binaries. The emitted ELF object, disassembly, and generated Lean suite are in `.lake/xdp/`.

The runner matches complete disassembled instruction sequences for these fixtures, including bounds checks, branch targets (relative displacements), and the relocation to the shared array map. It stops on an unrecognized sequence. The translation from these templates to the Lean model is trusted. Lean checks the isolation proofs and concrete conflict witnesses for the resulting models. Running the suite requires no kernel attachment.
