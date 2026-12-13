import subprocess
import unittest
from pathlib import Path

from packet import PacketTranslator


class PacketTranslationTests(unittest.TestCase):
    prefix = ["w2 = *(u32 *)(r1 + 0x4)", "w1 = *(u32 *)(r1 + 0x0)",
              "r3 = r1", "r3 += 0xd"]
    access = "w1 = *(u8 *)(r1 + 0xc)"

    def check_lean(self, ops, checks):
        instructions = []
        pc = 0
        for op in ops:
            instructions.append((pc, op))
            pc += 2 if op.endswith(" ll") else 1
        program = PacketTranslator("fixture", instructions).translate()
        proof = ("import XdpIsolation\nopen Xdp\n"
                 f"def fixture : Program := {program}\n" + checks)
        result = subprocess.run(["lake", "env", "lean", "--stdin"], input=proof, text=True,
                                capture_output=True, cwd=Path(__file__).resolve().parents[3])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return program

    def reject(self, prefix, body):
        ops = prefix + body + ["w0 = 0x2", "exit"]
        self.check_lean(ops, "example : checkIsolation fixture .exit = .unknown := by decide\n")

    def test_guard_targets_exit_instruction(self):
        self.check_lean(self.prefix + ["if r3 > r2 goto +0x2", self.access, "w0 = 2", "exit"],
                        "example : summarize {} fixture = some [(.read, .packet (some 12))] := by decide")

    def test_invalid_jump_targets(self):
        for target in (1, 4):
            with self.subTest(target=target):
                self.check_lean([f"goto +{target}", "r4 = 0x100000000 ll", "exit"],
                                "example : summarize {} fixture = none := by decide")
        with self.assertRaisesRegex(ValueError, "backward jump"):
            PacketTranslator("loop", [(0, "goto -1")]).translate()
        self.check_lean(["w0 = 1"], "example : summarize {} fixture = none := by decide")
        self.check_lean(["exit"], """
example : summarize {} (.packetCode [⟨0, .jump 0⟩, ⟨1, .exit⟩]) = none := by decide
""")

    def test_unsigned_comparison_and_pruning(self):
        # Both exits are reachable in the instruction graph. Only the chosen arm
        # is type-checked, so reaching the uninitialized load would yield unknown.
        cases = [("w3 == 1", True), ("r3 != r4", True), ("w3 < w4", True),
                 ("r3 <= 1", False), ("r3 > r4", True), ("w3 >= w4", False),
                 ("r3 < -1", True), ("r3 < 0xffffffff", True)]
        for condition, taken in cases:
            with self.subTest(condition=condition):
                bad = "w5 = *(u8 *)(r6 + 0)"
                arms = [bad, "exit", "exit"] if taken else ["exit", "exit", bad, "exit"]
                self.check_lean(["r3 = 0x100000001 ll", "w4 = 2",
                                 f"if {condition} goto +2"] + arms,
                                "example : summarize {} fixture = some [] := by decide")

    def test_guard_fact_is_local_to_one_arm(self):
        # Both successors reach the same access. Only the jump edge has the bound.
        self.reject(self.prefix, ["if r3 <= r2 goto +1", "goto +0", self.access])

    def test_success_edge_and_reversed_bounds(self):
        for condition in ("r3 <= r2", "r2 >= r3"):
            with self.subTest(condition=condition):
                self.check_lean(self.prefix + [f"if {condition} goto +1", "exit",
                                               self.access, "goto +1", "exit", "exit"],
                                "example : summarize {} fixture = "
                                "some [(.read, .packet (some 12))] := by decide")
        self.check_lean(self.prefix + ["if r2 < r3 goto +1", self.access, "exit"],
                        "example : summarize {} fixture = some [(.read, .packet (some 12))] := by decide")

    def test_guard_checks_wrong_offset(self):
        self.reject(self.prefix, ["if r3 > r2 goto +0x1",
                                  "w1 = *(u8 *)(r1 + 0xd)"])

    def test_packet_halfword_load(self):
        ops = self.prefix[:3] + [
            "r3 += 14", "if r3 > r2 goto +6", "r4 = *(u16 *)(r1 + 12)",
            "if r4 != 0xfedc goto +4", "r3 += 1", "if r3 > r2 goto +2",
            "w5 = *(u8 *)(r1 + 14)", "exit", "exit",
        ]
        self.check_lean(ops, """
def input (tail : List UInt8) : State :=
  { regs := fun _ => 0, stack := fun _ => 0, maps := fun _ _ => none,
    packet := List.replicate 12 0 ++ tail }
example : trace (input [0xdc, 0xfe, 0]) fixture = bytes .read 12 3 := by decide
example : trace (input [0xfe, 0xdc, 0]) fixture = bytes .read 12 2 := by decide
example : trace (input [0xdc]) fixture = [] := by decide
example : summarize {} fixture =
    some [(.read, .packet (some 12)), (.read, .packet (some 13)),
      (.read, .packet (some 14))] := by decide
""")

    def test_packet_halfword_store(self):
        ops = self.prefix[:3] + [
            "r3 += 14", "w4 = 0x12fedc", "if r3 > r2 goto +8",
            "*(u16 *)(r1 + 12) = w4", "if r3 > r2 goto +6", "r5 = *(u16 *)(r1 + 12)",
            "if r5 != 0xfedc goto +4", "r3 += 1", "if r3 > r2 goto +2",
            "w5 = *(u8 *)(r1 + 14)", "exit", "exit",
        ]
        self.check_lean(ops, """
def input (len : Nat) : State :=
  { regs := fun _ => 0, stack := fun _ => 0, maps := fun _ _ => none,
    packet := List.replicate len 0 }
example : trace (input 15) fixture = bytes .write 12 2 ++ bytes .read 12 3 := by decide
example : trace (input 13) fixture = [] := by decide
example : checkIsolation fixture (.packetLoad 0 (.lit 13) 1 .exit) =
    .possibleConflict := by decide
example : checkIsolation fixture (.packetLoad 0 (.lit 14) 1 .exit) = .verified := by decide
""")

    def test_halfword_access_requires_matching_packet_bound(self):
        for access in ("w5 = *(u16 *)(r1 + 12)", "*(u16 *)(r1 + 12) = w4"):
            with self.subTest(access=access):
                self.reject(self.prefix + ["w4 = 0"], ["if r3 > r2 goto +1", access])

    def test_halfword_frame_access_is_unsupported(self):
        self.reject(["w4 = 1"], ["*(u16 *)(r10 - 2) = w4"])
        self.reject(["w4 = 1", "*(u32 *)(r10 - 4) = w4"], ["w5 = *(u16 *)(r10 - 4)"])

    def test_packet_immediate_store_widths(self):
        cases = [(1, "0x12345678", "0x78"), (2, "0x12345678", "0x5678"),
                 (4, "0xa1b2c3d4", "0xa1b2c3d4"), (8, "0xfffffffe", "0xfffffffffffffffe"),
                 (8, "-0x2", "0xfffffffffffffffe")]
        for width, immediate, expected in cases:
            with self.subTest(width=width, immediate=immediate):
                ops = self.prefix[:3] + [
                    f"r3 += {12 + width}", "if r3 > r2 goto +9",
                    f"*(u{width * 8} *)(r1 + 12) = {immediate}", "if r3 > r2 goto +7",
                    f"r5 = *(u{width * 8} *)(r1 + 12)", f"r6 = {expected} ll",
                    "if r5 != r6 goto +3", "r3 += 1", "if r3 > r2 goto +1",
                    f"w5 = *(u8 *)(r1 + {12 + width})", "exit",
                ]
                self.check_lean(ops, f"""
def input (len : Nat) : State :=
  {{ regs := fun _ => 0, stack := fun _ => 0, maps := fun _ _ => none,
    packet := List.replicate len 0 }}
example : trace (input {13 + width}) fixture =
    bytes .write 12 {width} ++ bytes .read 12 {width + 1} := by decide
example : trace (input {11 + width}) fixture = [] := by decide
example : checkIsolation fixture (.packetLoad 0 (.lit {11 + width}) 1 .exit) =
    .possibleConflict := by decide
""")

    def test_immediate_store_requires_matching_packet_bound(self):
        self.reject(self.prefix, ["if r3 > r2 goto +1", "*(u16 *)(r1 + 12) = 0"])

    def test_immediate_store_rejects_context_and_scalar_bases(self):
        self.reject([], ["*(u32 *)(r1 + 0) = 0"])
        self.reject(["w1 = 1"], ["*(u32 *)(r1 + 0) = 0"])

    def test_frame_immediate_store_widths(self):
        cases = [(4, "0xfffffffe"), (8, "0xfffffffffffffffe")]
        for width, expected in cases:
            with self.subTest(width=width):
                self.assert_reads_byte_12([
                    f"*(u{width * 8} *)(r10 - {width}) = -2",
                    f"r5 = *(u{width * 8} *)(r10 - {width})", f"r6 = {expected} ll",
                    "if r5 != r6 goto +1", "r1 += 12",
                ])

    def test_invalid_frame_immediate_stores(self):
        for access in ("*(u8 *)(r10 - 1) = 0", "*(u16 *)(r10 - 2) = 0",
                       "*(u32 *)(r10 - 5) = 0", "*(u64 *)(r10 - 520) = 0"):
            with self.subTest(access=access):
                self.reject([], [access])
        self.reject(["*(u64 *)(r10 - 8) = -2"], ["*(u32 *)(r10 - 4) = 0"])

    def test_unsupported_opcode(self):
        with self.assertRaisesRegex(ValueError, "instruction 4"):
            PacketTranslator("bad", list(enumerate(self.prefix + ["r3 /= 2"]))).translate()

    def test_scalar_operations_compute_packet_offset(self):
        for reg, bits in (("w", 32), ("r", 64)):
            with self.subTest(bits=bits):
                # 47 -> 15 -> 31 -> 12
                self.assert_reads_byte_12([
                    f"{reg}4 = 47", f"{reg}4 &= 15", f"{reg}5 = 16",
                    f"{reg}4 |= {reg}5", f"{reg}4 ^= 19", "r1 += r4",
                ])
                self.assert_reads_byte_12([
                    f"{reg}4 = 8", f"{reg}5 = 3",
                    f"{reg}4 *= {reg}5", f"{reg}4 <<= 1", f"{reg}5 = {bits + 2}",
                    f"{reg}4 >>= {reg}5", "r1 += r4",
                ])

    def test_scalar_operation_widths(self):
        cases = [
            ("0x100000018", "w4 >>= 1"),
            ("0x80000003", "w4 *= 4"),
            ("0x8000000000000006", "r4 <<= 1"),
            ("0xfffffffffffffff3", "r4 ^= 0xffffffff"),
        ]
        for initial, op in cases:
            with self.subTest(op=op):
                self.assert_reads_byte_12([f"r4 = {initial} ll", op, "r1 += r4"])

    def test_scalar_operations_reject_pointers(self):
        for op in ("&=", "|=", "^=", "<<=", ">>=", "*="):
            with self.subTest(op=op):
                self.reject(self.prefix, [f"r3 {op} 1"])
        self.reject(self.prefix, ["r4 = 3", "r4 *= r1"])
        with self.assertRaisesRegex(ValueError, "mixed operand widths"):
            PacketTranslator("bad", [(0, "w4 &= r5")]).translate()

    def test_scalar_used_as_pointer(self):
        self.reject(["w1 = 1"], [self.access])

    def assert_reads_byte_12(self, setup):
        ops = self.prefix[:2] + setup + [
            "r3 = r1", "r3 += 0x1", "if r3 > r2 goto +0x1",
            "w1 = *(u8 *)(r1 + 0x0)", "w0 = 0x2", "exit",
        ]
        self.check_lean(ops, "example : summarize {} fixture = "
                        "some [(.read, .packet (some 12))] := by decide\n")

    def test_read_through_copied_pointer(self):
        ops = [self.prefix[0], "w0 = *(u32 *)(r1 + 0x0)", "r4 = r0", "w0 = 7",
               "r3 = r4", "r3 += 13", "if r3 > r2 goto +0x1",
               "w5 = *(u8 *)(r4 + 12)", "w0 = 0x2", "exit"]
        program = self.check_lean(ops, """
def input (len : Nat) : State :=
  { regs := fun _ => 0, stack := fun _ => 0, maps := fun _ _ => none,
    packet := List.replicate len 0 }
example : trace (input 13) fixture = [⟨.read, .packetByte 12⟩] := by decide
example : trace (input 12) fixture = [] := by decide
example : summarize {} fixture = some [(.read, .packet (some 12))] := by decide
""")
        self.assertIn(".alu .w64 .mov 4 (.reg 0)", program)
        self.assertIn(".load 1 5 4 (12)", program)

    def test_partial_pointer_copy(self):
        self.reject(self.prefix, ["w4 = w1", "if r3 > r2 goto +0x1", self.access])

    def test_unknown_offset_guard_uses_same_snapshot(self):
        ops = self.prefix + ["if r3 > r2 goto +0x7", "w4 = *(u8 *)(r1 + 0xc)",
                             "r1 += r4", "r3 = r1", "r3 += 1", "w4 = 42",
                             "if r3 > r2 goto +0x1", "w4 = *(u8 *)(r1 + 0)",
                             "w0 = 0x2", "exit"]
        self.check_lean(ops, "example : summarize {} fixture = some "
                        "[(.read, .packet (some 12)), (.read, .packet none)] := by decide\n")
        # A different unknown address is insufficient even if it has the same abstract value.
        ops[9] = "r1 += r4"
        self.check_lean(ops, "example : summarize {} fixture = none := by decide\n")

    def test_pointer_keeps_offset_after_register_reuse(self):
        self.assert_reads_byte_12(["r4 = 12", "r1 += r4", "r4 = 99"])

    def test_narrow_spill_discards_high_bits(self):
        self.assert_reads_byte_12(["r4 = 0x10000000c ll", "*(u32 *)(r10 - 4) = w4",
                                   "w5 = *(u32 *)(r10 - 4)", "r1 += r5"])

    def test_narrow_reload_discards_high_bits(self):
        self.assert_reads_byte_12(["r4 = 0x10000000c ll", "*(u64 *)(r10 - 8) = r4",
                                   "w5 = *(u32 *)(r10 - 8)", "r1 += r5"])

    def test_partial_overlap(self):
        self.reject(["r4 = 12", "*(u64 *)(r10 - 0x8) = r4"],
                    ["*(u32 *)(r10 - 0x4) = w4"] + self.prefix +
                    ["if r3 > r2 goto +0x1", self.access])


if __name__ == "__main__":
    unittest.main()
