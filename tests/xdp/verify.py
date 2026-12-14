"""Compile the fixtures, recognize complete instruction streams, and check all pairs."""
import itertools
import os
import re
import shutil
import subprocess
from pathlib import Path
from textwrap import indent

from computed_offsets.check import dependency_checks
from protocols.check import protocol_checks
from translator.packet import PacketTranslator

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / ".lake/xdp"
# Expected byte offsets and widths, independent of the generated instructions.
STORES = {"storeByte": (16, 1), "storeHalf": (18, 2),
          "storeWord": (20, 4), "storeDouble": (24, 8)}
FIXTURES = {
    "protocols": {"inspectVlan", "rewriteVlan", "inspectIPv4"},
    "scalar_ops": {"bitOffset", "shiftOffset", "copyHalf"},
    "immediate_stores": set(STORES),
    "packet_offsets": {"read12", "alsoRead12", "read13", "write12", "write13"},
    "computed_offsets": {"computed12"},
    "branches": {"branchRead"},
    "map_accesses": {"set0", "get0", "set1"},
}


def llvm_tool(name):
    override = os.environ.get(name.upper().replace("-", "_"))
    if override or shutil.which(name):
        return override or shutil.which(name)
    candidates = sorted(Path.home().glob(f".rustup/toolchains/*/lib/rustlib/*/bin/{name}"))
    if not candidates:
        raise SystemExit(f"Install LLVM or set {name.upper().replace('-', '_')}.")
    return str(candidates[-1])


def map_fixtures():
    # Match the entire function, including jump distances, context/stack offsets,
    # helper ID, relocation site and symbol. A compiler change requires review.
    patterns = {}
    ret = ["w0 = 0x2", "exit"]
    for key, reg in [(0, "w1"), (1, "w6")]:
        head = [f"{reg} = {key:#x}", f"*(u32 *)(r10 - 0x4) = {reg}", "r2 = r10",
                "r2 += -0x4", "r1 = 0x0 ll", "reloc 32 R_BPF_64_64 counters", "call 0x1"]
        load = ["w1 = *(u32 *)(r0 + 0x0)"]
        store = (["w1 = 0x1"] if key == 0 else []) + [f"*(u32 *)(r0 + 0x0) = {reg}"]
        for body, hit in [(load, ".valueLoad 1 .exit"), (store, ".valueStore (.lit 1) .exit")]:
            guard = f"if r0 == 0x0 goto +{len(body):#x}"
            patterns[tuple(head + [guard] + body + ret)] = f".lookup 0 (.lit {key}) ({hit}) .exit"
    return patterns


def translate(dump, expected):
    sections = re.split(r"^Disassembly of section ([^:]+):$", dump, flags=re.M)
    if "file format elf64-bpf" not in sections[0]:
        raise ValueError("Expected eBPF ELF disassembly")
    patterns = map_fixtures()
    programs = {}
    for section, body in zip(sections[1::2], sections[2::2]):
        name = section.removeprefix("xdp/")
        if section != "xdp/" + name or name not in expected or name in programs:
            raise ValueError(f"Unexpected executable section {section}")
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        if lines.pop(0) != f"0000000000000000 <{name}>:":
            raise ValueError(f"Unexpected entry point in {section}")
        ops = []
        instructions = []
        next_pc = 0
        for line in lines:
            relocation = re.fullmatch(r"([0-9a-f]+):\s+(R_BPF_\w+)\s+(\w+)", line)
            if relocation:
                address, kind, symbol = relocation.groups()
                ops.append(f"reloc {int(address, 16)} {kind} {symbol}")
            else:
                insn = re.fullmatch(r"(\d+):\s+(.+?)(?: <[^<>]+>)?", line)
                if not insn:
                    raise ValueError(f"Unsupported disassembly line {line}")
                pc, op = int(insn[1]), insn[2]
                if pc != next_pc:
                    raise ValueError(f"{name} instruction {pc}: expected instruction {next_pc}")
                next_pc += 2 if op.endswith(" ll") else 1
                ops.append(op)
                instructions.append((pc, op))
        if tuple(ops) in patterns:
            programs[name] = patterns[tuple(ops)]
        elif any(op.startswith("reloc ") for op in ops):
            raise ValueError(f"{name}: unexpected relocated instruction sequence")
        else:
            programs[name] = PacketTranslator(name, instructions).translate()
    if programs.keys() != expected:
        raise ValueError(f"Missing sections: {expected - programs.keys()}")
    return programs


def lean_definition(name, model):
    return f"def {name} : Program :=\n" + indent(model, "  ")


def instruction_checks(programs):
    # Fail if optimization removes an instruction even when the offset stays the same.
    required = {
        "bitOffset": [f".alu .w32 .{op} " for op in ("band", "bor", "xor")],
        "shiftOffset": [f".alu .w64 .{op} " for op in ("mul", "lsh", "rsh")],
        "copyHalf": [".load 2 ", ".store 2 "],
    }
    for name, (_, width) in STORES.items():
        required[name] = [f".storeImm {width} "]
    for name, instructions in required.items():
        for instruction in instructions:
            if instruction not in programs[name]:
                raise ValueError(f"{name}: missing expected instruction {instruction.strip()}")

    checks = ["def longPacket : State := { witness with packet := List.replicate 34 0 }",
              "example : trace witness copyHalf = bytes .read 12 2 := by decide +kernel",
              "example : trace longPacket copyHalf = bytes .read 12 2 ++ bytes .write 32 2 := by decide +kernel",
              "example : summarize {} copyHalf = some (packetRegions .read (some 12) 2 ++ "
              "packetRegions .write (some 32) 2) := by decide +kernel"]
    for name in ("bitOffset", "shiftOffset"):
        checks.extend([f"example : trace witness {name} = bytes .read 12 1 := by decide +kernel",
                       f"example : summarize {{}} {name} = expectedReads [12] := by decide +kernel"])
    for name, (offset, width) in STORES.items():
        checks.extend([f"example : trace witness {name} = [] := by decide +kernel",
                       f"example : trace longPacket {name} = bytes .write {offset} {width} := by decide +kernel",
                       f"example : summarize {{}} {name} = "
                       f"some (packetRegions .write (some {offset}) {width}) := by decide +kernel"])
    return checks


def lean_suite(programs, extra_checks):
    lines = ["import XdpIsolation", "open Xdp", "namespace CompiledFixtures"]
    for name, model in programs.items():
        lines.append(lean_definition(name, model))
    lines.extend(["def witness : State :=",
                  "  { regs := fun _ => 0, stack := fun _ => 0,",
                  "    packet := List.replicate 14 0, maps := fun _ _ => some 0 }"])
    lines.extend([
        "def branchInput (tag : UInt8) : State := { witness with packet := tag :: List.replicate 5 0 }",
        "def branchReads (offset : Nat) : List Event := [⟨.read, .packetByte 0⟩, ⟨.read, .packetByte offset⟩]",
        "example : trace (branchInput 7) branchRead = branchReads 3 := by decide +kernel",
        "example : trace (branchInput 0) branchRead = branchReads 5 := by decide +kernel",
        "def expectedReads (offsets : List Nat) : Option Summary := "
        "some (offsets.map fun n => (.read, .packet (some n)))",
        "example : summarize {} branchRead = expectedReads [0,3,5] ∨ "
        "summarize {} branchRead = expectedReads [0,5,3] := by decide +kernel",
    ])
    lines.extend(instruction_checks(programs))
    lines.extend(protocol_checks())
    lines.extend(extra_checks)
    # Independent expectations. Put the writer first in negative proofs.
    conflicts = {frozenset((reader, "write12")): ("write12", reader, ".packetByte 12")
                 for reader in ("read12", "alsoRead12", "computed12", "bitOffset", "shiftOffset", "copyHalf")}
    conflicts[frozenset(("set0", "get0"))] = ("set0", "get0", ".mapEntry 0 0")
    for reader in ("read13", "copyHalf"):
        conflicts[frozenset((reader, "write13"))] = ("write13", reader, ".packetByte 13")
    for reader in FIXTURES["protocols"]:
        for writer, offset in [("write12", 12), ("write13", 13)]:
            conflicts[frozenset((reader, writer))] = (writer, reader, f".packetByte {offset}")
    for writer, reader, offset in [
        ("rewriteVlan", "inspectVlan", 14),
        ("rewriteVlan", "inspectIPv4", 14),
        ("storeByte", "inspectVlan", 16),
        ("storeWord", "inspectIPv4", 23),
    ]:
        conflicts[frozenset((reader, writer))] = (writer, reader, f".packetByte {offset}")
    # Isolated quantifies over the two inputs independently.
    witnesses = {"inspectVlan": "vlanFrame 100", "rewriteVlan": "vlanFrame 100",
                 "inspectIPv4": "ipFrame 0x45 17", "storeByte": "longPacket", "storeWord": "longPacket"}
    for p, q in itertools.combinations(sorted(programs), 2):
        conflict = conflicts.get(frozenset((p, q)))
        if conflict:
            writer, reader, loc = conflict
            lines.extend([f"example : checkIsolation {p} {q} = .possibleConflict := by decide +kernel",
                          f"example : ¬ Isolated {writer} {reader} := by",
                          "  intro h", f"  exact h.1 ({loc})",
                          f"    ⟨{witnesses.get(writer, 'witness')}, rfl, by decide +kernel⟩",
                          f"    ⟨{witnesses.get(reader, 'witness')}, rfl, by decide +kernel⟩"])
        else:
            lines.append(f"example : Isolated {p} {q} := checkIsolation_sound _ _ (by decide +kernel)")
        lines.append(f'#eval ("{p} / {q}", checkIsolation {p} {q})')
    return "\n".join(lines + ["end CompiledFixtures", ""])


def compile_fixture(behavior):
    target = BUILD / behavior
    target.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).resolve().parent / behavior / "programs.c"
    ir, obj = target / "programs.ll", target / "programs.o"
    subprocess.run([os.getenv("CLANG", "clang"), "-target", "bpfel", "-O2", "-g", "-S",
                    "-emit-llvm", source, "-o", ir], check=True)
    cpu = "v4" if behavior == "immediate_stores" else "v3"
    subprocess.run([llvm_tool("llc"), f"-mcpu={cpu}", "-filetype=obj", ir, "-o", obj], check=True)
    dump = subprocess.check_output([llvm_tool("llvm-objdump"), "-dr", "--no-show-raw-insn", obj],
                                   text=True)
    obj.with_suffix(".dis").write_text(dump)
    return dump


def main():
    programs = {}
    extra_checks = []
    for behavior, expected in FIXTURES.items():
        dump = compile_fixture(behavior)
        programs.update(translate(dump, expected))
        if behavior == "computed_offsets":
            extra_checks.extend(dependency_checks(dump, translate))
    suite = BUILD / "CompiledFixtures.lean"
    suite.write_text(lean_suite(programs, extra_checks))
    subprocess.run(["lake", "build", "XdpIsolation"], cwd=ROOT, check=True)
    subprocess.run(["lake", "env", "lean", suite], cwd=ROOT, check=True)
    for behavior, names in FIXTURES.items():
        directory = Path(__file__).resolve().parent / behavior / "lean"
        directory.mkdir(exist_ok=True)
        for name in sorted(names):
            definition = lean_definition(name, programs[name])
            path = directory / f"{name}.lean"
            path.write_text(f"-- Generated from {name} in tests/xdp/{behavior}/programs.c\n"
                            "import XdpIsolation\n\nopen Xdp\nnamespace CompiledFixtures\n\n"
                            f"{definition}\n\nend CompiledFixtures\n")
            subprocess.run(["lake", "env", "lean", path], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
