"""Decode packet fixture disassembly, preserving register operands for Lean."""
import re

REG = r"[rw](?:10|[0-9])"
IMM = r"-?(?:0x[0-9a-f]+|[0-9]+)"
ARG = rf"(?:{REG}|{IMM})"
ALU = {"=": "mov", "+=": "add", "-=": "sub", "*=": "mul", "&=": "band",
       "|=": "bor", "^=": "xor", "<<=": "lsh", ">>=": "rsh"}
ALU_OP = "|".join(map(re.escape, ALU))
MEM = rf"\*\(u(8|16|32|64) \*\)\((r(?:10|[0-9])) ([+-]) ({IMM})\)"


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
        branch = re.fullmatch(rf"if ({REG}) (==|!=|<=|>=|<|>) ({ARG}) goto ([+-])({IMM})", op)
        jump = re.fullmatch(rf"goto ([+-])({IMM})", op)
        if branch or jump:
            sign, amount = (branch or jump).groups()[-2:]
            delta = displacement(sign, amount)
            if delta < 0:
                raise ValueError(f"{self.name} instruction {pc}: backward jump")
            target = pc + 1 + delta
            if jump:
                return f".jump {target}"
            left, operator, right = branch.groups()[:3]
            kind = {"==": "eq", "!=": "ne", "<": "lt", "<=": "le", ">": "gt", ">=": "ge"}[operator]
            size, arg = self.operands(pc, left, right)
            return f".branch .{size} .{kind} {register(left)} ({arg}) {target}"
        load = re.fullmatch(rf"({REG}) = {MEM}", op)
        if load:
            dst, bits, base, sign, imm = load.groups()
            return (f".load {int(bits) // 8} {register(dst)} {register(base)} "
                    f"({displacement(sign, imm)})")
        store = re.fullmatch(rf"{MEM} = ({ARG})", op)
        if store:
            bits, base, sign, imm, src = store.groups()
            address = f"{int(bits) // 8} {register(base)} ({displacement(sign, imm)})"
            if re.fullmatch(REG, src):
                return f".store {address} {register(src)}"
            return f".storeImm {address} ({int(src, 0)})"
        alu = re.fullmatch(rf"({REG}) ({ALU_OP}) ({ARG})", op)
        wide = re.fullmatch(rf"(r[0-9]) = ({IMM}) ll", op)
        if alu or wide:
            dst, operator, src = alu.groups() if alu else (wide[1], "=", wide[2])
            size, arg = self.operands(pc, dst, src)
            kind = ALU[operator]
            return f".alu .{size} .{kind} {register(dst)} ({arg})"
        raise ValueError(f"{self.name} instruction {pc} ({op}): unsupported instruction")

    def operands(self, pc, dst, src):
        if re.fullmatch(REG, src):
            if src[0] != dst[0]:
                raise ValueError(f"{self.name} instruction {pc}: mixed operand widths")
            arg = f".reg {register(src)}"
        else:
            arg = f".imm ({int(src, 0)})"
        return ("w32" if dst.startswith("w") else "w64"), arg

    def translate(self):
        rows = [f"⟨{pc}, {self.decode(pc, op)}⟩" for pc, op in self.instructions]
        return "(.packetCode [\n  " + ",\n  ".join(rows) + "])"
