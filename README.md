# Checking isolation property between XDP programs

Two programs are **isolated** if every packet byte or map entry they can both
access is read-only for both. If two programs are isolated, there is no dependency between them. 
They can be installed in arbitrary order in the XDP filter chain. 

## From C to Lean

```text
XDP program in C 
    │  Clang
    ▼
LLVM IR
    │  llc
    ▼
eBPF bytecode in an ELF object
    │  llvm-objdump
    ▼
eBPF disassembly
    │  Python translator (tests/xdp/verify.py)
    ▼
Lean Program A                Lean Program B
    │  summarize                  │  summarize
    ▼                             ▼
Reads and writes of A         Reads and writes of B
    └──────────────┬──────────────┘
                   ▼
             checkIsolation
                   │
       verified / possibleConflict / unknown
```

## How the checker works

[`checkIsolation p q`](XdpIsolation.lean) calls `summarize` on each program
to list its possible reads and writes. The possible returns of `checkIsolation` are:

- `.unknown` means at least one summary failed.
   This can happen when unsupported instruction is encountered. 
- `.possibleConflict` means both summaries succeeded, but two accesses may
  touch the same location and at least one writes. For example, a write to
  an unknown key in map 3 may overlap a read of key 7 in map 3. 
- `.verified` means every pair of accesses either consists of two reads or
  touches separate locations.

If both summaries succeed, it compares each access in one summary with every access in the other.

`summarize` performs symbolic exeuction on the input Lean representation of XDP program.
The main idea of the symbolic execution is to introduce a context that maps each register/stack address to its kind, which tracks whether a particular register/stack address contains a scalar, pointer to packet or pointer to ebpf map.

| State | How Lean models it |
| --- | --- |
| Registers and stack | Lean tracks scalar values, pointer kinds, and aligned stack spills and reloads. |
| Packet | A list of bytes. A two-byte store at offset 12 writes both byte 12 and byte 13. |
| Maps | Each shared location is a map ID and a key. |

## What Lean proves

```lean
def Isolated (p q : Program) : Prop :=
  Disjoint (writes p) (reads q) ∧ Disjoint (reads p) (writes q) ∧
  Disjoint (writes p) (writes q)

theorem checkIsolation_sound (p q : Program)
    (h : checkIsolation p q = .verified) : Isolated p q
```
This theorem proves if `checkIsolation` returns `.verified`, for any possible concrete initial state,
which consists of register, stack, packet, maps states,
neither program can write a location the other reads or writes.

## Modeling decisions

- **Packets** are tracked by byte so a two-byte write at offset 12 conflicts
  with a read at offset 13.
- **Maps** are tracked by map ID and key so different entries stay separate.
  A lookup counts as a read even on a miss because an insertion could change
  the result.
- **Unknown values** must cover all inputs. We follow both branches when a
  condition is unknown. An unknown offset may touch any packet byte, and an
  unknown key may touch any entry in its map.

## Example

The [`computed12` C fixture](tests/xdp/computed_offsets/programs.c) adds two
stack values, 8 and 4, then checks the packet bounds before reading one byte.
In the [generated Lean program](tests/xdp/computed_offsets/lean/computed12.lean),
the checker follows the stack reloads and computes offset 12. A 12-byte packet
is too short for the read. A 13-byte packet allows it.

| Pair | Verdict | Reason |
| --- | --- | --- |
| `computed12` and `write12` | `.possibleConflict` | Both can access byte 12 and one writes it. |
| `computed12` and `write13` | `.verified` | The read and write touch different bytes. |
| `computed12` and `read12` | `.verified` | Both only read byte 12. |

## Checking the proofs and examples

Run `lake build` and then `python3 tests/xdp/verify.py` to check the proofs
and compiled examples. Inspect the generated IR, bytecode, disassembly, and
Lean checks under `.lake/xdp/`.
