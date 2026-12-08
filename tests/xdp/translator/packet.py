"""Decode packet fixture disassembly, preserving register operands for Lean."""
import re

REG = r"[rw](?:10|[0-9])"
IMM = r"-?(?:0x[0-9a-f]+|[0-9]+)"
ARG = rf"(?:{REG}|{IMM})"
MEM = rf"\*\(u(8|32|64) \*\)\((r(?:10|[0-9])) ([+-]) ({IMM})\)"


def register(name):
    return int(name[1:])


def displacement(sign, value):
    return int(value, 0) * (1 if sign == "+" else -1)


class PacketTranslator:
    def __init__(self, name, instructions):
        self.name = name
        self.instructions = instructions

    def decode(self, pc, op):
        if op == "exit":
            return ".exit"
        branch = re.fullmatch(rf"if (r(?:10|[0-9])) > (r(?:10|[0-9])) goto \+({IMM})", op)
        if branch:
            left, right, jump = branch.groups()
            return f".guardGt {register(left)} {register(right)} {pc + 1 + int(jump, 0)}"
        load = re.fullmatch(rf"({REG}) = {MEM}", op)
        if load:
            dst, bits, base, sign, imm = load.groups()
            return (f".load {int(bits) // 8} {register(dst)} {register(base)} "
                    f"({displacement(sign, imm)})")
        store = re.fullmatch(rf"{MEM} = ({REG})", op)
        if store:
            bits, base, sign, imm, src = store.groups()
            return (f".store {int(bits) // 8} {register(base)} "
                    f"({displacement(sign, imm)}) {register(src)}")
        alu = re.fullmatch(rf"({REG}) (=|\+=|-=) ({ARG})", op)
        wide = re.fullmatch(rf"(r[0-9]) = ({IMM}) ll", op)
        if alu or wide:
            dst, operator, src = alu.groups() if alu else (wide[1], "=", wide[2])
            if re.fullmatch(REG, src):
                if src[0] != dst[0]:
                    raise ValueError(f"{self.name} instruction {pc}: mixed ALU widths")
                arg = f".reg {register(src)}"
            else:
                arg = f".imm ({int(src, 0)})"
            kind = {"=": "mov", "+=": "add", "-=": "sub"}[operator]
            size = "w32" if dst.startswith("w") else "w64"
            return f".alu .{size} .{kind} {register(dst)} ({arg})"
        raise ValueError(f"{self.name} instruction {pc} ({op}): unsupported instruction")

    def translate(self):
        rows = [f"⟨{pc}, {self.decode(pc, op)}⟩" for pc, op in self.instructions]
        return "(.packetCode [\n  " + ",\n  ".join(rows) + "])"
