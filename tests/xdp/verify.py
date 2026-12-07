"""Compile the fixtures, recognize complete instruction streams, and check all pairs."""
import itertools
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / ".lake/xdp"
NAMES = {"read12", "alsoRead12", "read13", "write12", "set0", "get0", "set1"}


def llvm_tool(name):
    override = os.environ.get(name.upper().replace("-", "_"))
    if override or shutil.which(name):
        return override or shutil.which(name)
    candidates = sorted(Path.home().glob(f".rustup/toolchains/*/lib/rustlib/*/bin/{name}"))
    if not candidates:
        raise SystemExit(f"Install LLVM or set {name.upper().replace('-', '_')}.")
    return str(candidates[-1])


def fixtures():
    # Match the entire function, including jump distances, context/stack offsets,
    # helper ID, relocation site and symbol. A compiler change requires review.
    patterns = {}
    ret = ["w0 = 0x2", "exit"]
    for offset in (12, 13):
        head = ["w2 = *(u32 *)(r1 + 0x4)", "w1 = *(u32 *)(r1 + 0x0)",
                "r3 = r1", f"r3 += {offset + 1:#x}"]
        load = [f"w1 = *(u8 *)(r1 + {offset:#x})"]
        store = ["w2 = 0x1", f"*(u8 *)(r1 + {offset:#x}) = w2"]
        for body, model in [(load, f".packetLoad 1 (.lit {offset}) 1 .exit"),
                            (store, f".packetStore (.lit {offset}) 1 (.lit 1) .exit")]:
            guard = f"if r3 > r2 goto +{len(body):#x}"
            patterns[tuple(head + [guard] + body + ret)] = model

    for key, reg in [(0, "w1"), (1, "w6")]:
        head = [f"{reg} = {key:#x}", f"*(u32 *)(r10 - 0x4) = {reg}", "r2 = r10",
                "r2 += -0x4", "r1 = 0x0 ll", "reloc 32 R_BPF_64_64 counters", "call 0x1"]
        load = ["w1 = *(u32 *)(r0 + 0x0)"]
        store = (["w1 = 0x1"] if key == 0 else []) + [f"*(u32 *)(r0 + 0x0) = {reg}"]
        for body, hit in [(load, ".valueLoad 1 .exit"), (store, ".valueStore (.lit 1) .exit")]:
            guard = f"if r0 == 0x0 goto +{len(body):#x}"
            patterns[tuple(head + [guard] + body + ret)] = f".lookup 0 (.lit {key}) ({hit}) .exit"
    return patterns


def translate(dump):
    sections = re.split(r"^Disassembly of section ([^:]+):$", dump, flags=re.M)
    if "file format elf64-bpf" not in sections[0]:
        raise ValueError("Expected eBPF ELF disassembly")
    patterns = fixtures()
    programs = {}
    for section, body in zip(sections[1::2], sections[2::2]):
        name = section.removeprefix("xdp/")
        if section != "xdp/" + name or name not in NAMES or name in programs:
            raise ValueError(f"Unexpected executable section {section}")
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        if lines.pop(0) != f"0000000000000000 <{name}>:":
            raise ValueError(f"Unexpected entry point in {section}")
        ops = []
        for line in lines:
            relocation = re.fullmatch(r"([0-9a-f]+):\s+(R_BPF_\w+)\s+(\w+)", line)
            if relocation:
                address, kind, symbol = relocation.groups()
                ops.append(f"reloc {int(address, 16)} {kind} {symbol}")
            else:
                insn = re.fullmatch(r"\d+:\s+(.+?)(?: <[^<>]+>)?", line)
                if not insn:
                    raise ValueError(f"Unsupported disassembly line {line}")
                ops.append(insn[1])
        if tuple(ops) not in patterns:
            raise ValueError(f"Unsupported instruction sequence in {section}; see toys.dis")
        programs[name] = patterns[tuple(ops)]
    if programs.keys() != NAMES:
        raise ValueError(f"Missing sections: {NAMES - programs.keys()}")
    return programs


def lean_suite(programs):
    lines = ["import XdpIsolation", "open Xdp", "namespace CompiledFixtures"]
    for name, model in programs.items():
        lines.append(f"def {name} : Program := {model}")
    lines.extend(["def witness : State :=",
                  "  { regs := fun _ => 0, stack := fun _ => 0,",
                  "    packet := List.replicate 14 0, maps := fun _ _ => some 0 }"])
    # Independent expectations. Put the writer first in negative proofs.
    conflicts = {frozenset((reader, "write12")): ("write12", reader, ".packetByte 12")
                 for reader in ("read12", "alsoRead12")}
    conflicts[frozenset(("set0", "get0"))] = ("set0", "get0", ".mapEntry 0 0")
    for p, q in itertools.combinations(sorted(programs), 2):
        conflict = conflicts.get(frozenset((p, q)))
        if conflict:
            writer, reader, loc = conflict
            lines.extend([f"example : checkIsolation {p} {q} = .possibleConflict := by decide",
                          f"example : ¬ Isolated {writer} {reader} := by",
                          "  intro h", f"  exact h.1 ({loc})",
                          "    ⟨witness, rfl, by decide⟩ ⟨witness, rfl, by decide⟩"])
        else:
            lines.append(f"example : Isolated {p} {q} := checkIsolation_sound _ _ (by decide)")
        lines.append(f'#eval ("{p} / {q}", checkIsolation {p} {q})')
    return "\n".join(lines + ["end CompiledFixtures", ""])


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    ir, obj = BUILD / "toys.ll", BUILD / "toys.o"
    subprocess.run([os.getenv("CLANG", "clang"), "-target", "bpfel", "-O2", "-g", "-S",
                    "-emit-llvm", ROOT / "tests/xdp/toys.c", "-o", ir], check=True)
    subprocess.run([llvm_tool("llc"), "-mcpu=v3", "-filetype=obj", ir, "-o", obj], check=True)
    dump = subprocess.check_output([llvm_tool("llvm-objdump"), "-dr", "--no-show-raw-insn", obj],
                                   text=True)
    (BUILD / "toys.dis").write_text(dump)
    suite = BUILD / "CompiledFixtures.lean"
    suite.write_text(lean_suite(translate(dump)))
    subprocess.run(["lake", "build", "XdpIsolation"], cwd=ROOT, check=True)
    subprocess.run(["lake", "env", "lean", suite], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
