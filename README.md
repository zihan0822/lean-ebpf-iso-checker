# What the checker checks 

The checker asks whether two XDP programs can access the same packet byte or
map entry when at least one program writes to it. Two reads are always compatible.

## From C to a verdict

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
    │  Python translator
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

## What Lean models
The inductive symbolic execution function `summarize` produces a summary for a given ebpf Lean program, which is translated from its ebpf byte code source. The summary is essentially a set of read, write operations made on the input packet and the ebpf map. We then check whether the RW set intersects with each other for a particular pair of ebpf programs to detect possible interference. 

The main idea of the symbolic execution is to introduce a context that maps each register/stack address to its kind, which a particular register/stack address contains a scalar, pointer to packet or pointer to ebpf map.

| State | How Lean models it |
| --- | --- |
| Registers and stack | Lean tracks scalar values, pointer kinds, and aligned stack spills and reloads. |
| Packet | A list of bytes. A two-byte store at offset 12 writes both byte 12 and byte 13. |
| Maps | Each shared location is a map ID and a key. |

## Example

The [`computed12` C fixture](tests/xdp/computed_offsets/programs.c) adds two
stack values, 8 and 4, then checks the packet bounds before reading one byte.
In the [generated Lean program](tests/xdp/computed_offsets/lean/computed12.lean),
the checker follows the stack reloads and computes offset 12. A 12-byte packet
is too short for the read. A 13-byte packet allows it.

| Pair | Verdict | Reason |
| --- | --- | --- |
| `computed12` and `write12` | `possibleConflict` | Both can access byte 12 and one writes it. |
| `computed12` and `write13` | `verified` | The read and write touch different bytes. |
| `computed12` and `read12` | `verified` | Both only read byte 12. |

## What the proof guarantees

The theorem `checkIsolation_sound` proves that every concrete access is covered by its program's summary for any input packet. 

Run `lake build` and then `python3 tests/xdp/verify.py` to check the proofs
and compiled examples. Inspect the generated IR, bytecode, disassembly, and
Lean checks under `.lake/xdp/`.
