"""Lower straight-line eBPF scalar code and guarded packet accesses to Xdp.Program."""
import re
from dataclasses import dataclass

REG = r"[rw](?:10|[0-9])"
IMM = r"-?(?:0x[0-9a-f]+|[0-9]+)"
ARG = rf"(?:{REG}|{IMM})"
MEM = rf"\*\(u(8|32|64) \*\)\((r(?:10|[0-9])) ([+-]) ({IMM})\)"


def lit(n):
    return f"(.lit {n})"


def narrow(bits, expr):
    return f"(.narrow .w{bits} {expr})"


@dataclass(frozen=True)
class Packet:
    # Terms refer to immutable Lean temporaries, even after a BPF register is reused.
    terms: tuple = ()
    displacement: int = 0

    def shift(self, n):
        return Packet(self.terms, self.displacement + n)

    def expr(self):
        expr = lit(self.displacement % (1 << 64))
        for kind, term in self.terms:
            expr = f"(.word .w64 .{kind} {expr} {term})"
        return expr


class PacketTranslator:
    def __init__(self, name, instructions):
        self.name = name
        self.instructions = instructions
        self.regs = {1: "context", 10: "frame"}
        self.stack = {}
        self.steps = []
        self.next_temp = 11
        self.guard = None
        self.accesses = 0

    def fail(self, reason):
        raise ValueError(f"{self.name} instruction {self.pc} ({self.op}): {reason}")

    def value(self, reg):
        return self.regs.get(int(reg[1:]))

    def scalar(self, arg):
        if re.fullmatch(IMM, arg):
            return lit(int(arg, 0) % (1 << 64))
        value = self.value(arg)
        if not isinstance(value, int):
            self.fail(f"expected a known scalar register type for {arg}")
        return f"(.reg {value})"

    def define(self, dst, operation, operands):
        temp = self.next_temp
        self.next_temp += 1
        self.steps.append(f"{operation} {temp} {operands}")
        self.regs[int(dst[1:])] = temp

    def alu(self, dst, op, arg):
        bits = 32 if dst.startswith("w") else 64
        dst_id = int(dst[1:])
        left = self.value(dst)
        register = re.fullmatch(REG, arg)
        right = self.value(arg) if register else None
        if dst_id == 10 or (register and dst[0] != arg[0]):
            self.fail("invalid register width or destination")
        if op == "=" and register and right is not None and not isinstance(right, int):
            if bits != 64:
                self.fail("partial pointer copy")
            self.regs[dst_id] = right
        elif op in ("+=", "-=") and bits == 64 and isinstance(left, Packet):
            if register:
                kind = "add" if op == "+=" else "sub"
                term = (kind, self.scalar(arg))
                self.regs[dst_id] = Packet(left.terms + (term,), left.displacement)
            else:
                self.regs[dst_id] = left.shift(int(arg, 0) * (1 if op == "+=" else -1))
        else:
            rhs = self.scalar(arg)
            if op == "=":
                expr = narrow(bits, rhs)
            else:
                kind = "add" if op == "+=" else "sub"
                expr = f"(.word .w{bits} .{kind} {self.scalar(dst)} {rhs})"
            self.define(dst, ".assign", expr)

    def memory(self, bits, base, disp, reg, load):
        address = self.value(base)
        reg_id = int(reg[1:])
        if reg_id == 10 and load:
            self.fail("write to frame pointer")
        if address == "context" and load and bits == 32 and disp in (0, 4):
            self.regs[reg_id] = Packet() if disp == 0 else "end"
            return
        width = bits // 8
        if address == "frame":
            if bits not in (32, 64) or not -512 <= disp <= -width or disp % width:
                self.fail("unsupported stack slot")
            slot = -disp
            if load:
                if self.stack.get(slot, 0) < width:
                    self.fail("uninitialized or overlapping stack reload")
                self.define(reg, ".stackLoad", str(slot))
                if self.stack[slot] > width:
                    self.define(reg, ".assign", narrow(bits, self.scalar(reg)))
            else:
                for start, size in self.stack.items():
                    if start != slot and max(-start, disp) < min(-start + size, disp + width):
                        self.fail("overlapping stack slots")
                self.stack[slot] = width
                self.steps.append(f".stackStore {slot} {narrow(bits, self.scalar(reg))}")
            return
        if not isinstance(address, Packet):
            self.fail("unrecognized memory base")
        offset = address.shift(disp)
        if self.guard != offset.shift(width):
            self.fail("access does not match its packet bounds guard")
        self.guard = None
        self.accesses += 1
        if load:
            self.define(reg, ".packetLoad", f"{offset.expr()} {width}")
        else:
            self.steps.append(f".packetStore {offset.expr()} {width} {self.scalar(reg)}")

    def translate(self):
        ops = self.instructions
        for index, (self.pc, self.op) in enumerate(ops):
            if index == len(ops) - 2 and self.op == "w0 = 0x2" and ops[-1][1] == "exit":
                if self.guard is not None or not self.accesses:
                    self.fail("expected a guarded packet access")
                program = ".exit"
                for depth in reversed(range(len(self.steps))):
                    separator = " " if program == ".exit" else "\n" + "  " * (depth + 1)
                    program = f"({self.steps[depth]}{separator}{program})"
                return program
            branch = re.fullmatch(rf"if ({REG}) > ({REG}) goto \+({IMM})", self.op)
            if branch:
                left, right, jump = branch.groups()
                bound = self.value(left)
                if (not left.startswith("r") or not right.startswith("r")
                        or not isinstance(bound, Packet) or self.value(right) != "end"
                        or self.guard is not None or self.pc + 1 + int(jump, 0) != ops[-2][0]):
                    self.fail("unsupported packet bounds branch or target")
                self.guard = bound
                continue
            load = re.fullmatch(rf"({REG}) = {MEM}", self.op)
            store = re.fullmatch(rf"{MEM} = ({REG})", self.op)
            if load or store:
                if load:
                    reg, bits, base, sign, imm = load.groups()
                else:
                    bits, base, sign, imm, reg = store.groups()
                self.memory(int(bits), base, int(imm, 0) * (1 if sign == "+" else -1),
                            reg, bool(load))
                continue
            wide = re.fullmatch(rf"(r[0-9]) = ({IMM}) ll", self.op)
            if wide:
                self.alu(wide[1], "=", wide[2])
                continue
            alu = re.fullmatch(rf"({REG}) (=|\+=|-=) ({ARG})", self.op)
            if alu:
                self.alu(*alu.groups())
                continue
            self.fail("unsupported instruction")
        raise ValueError(f"{self.name}: missing XDP_PASS return")
