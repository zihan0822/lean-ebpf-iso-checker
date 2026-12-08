import subprocess
import unittest
from pathlib import Path

from packet import PacketTranslator


class PacketTranslationTests(unittest.TestCase):
    prefix = ["w2 = *(u32 *)(r1 + 0x4)", "w1 = *(u32 *)(r1 + 0x0)",
              "r3 = r1", "r3 += 0xd"]
    access = "w1 = *(u8 *)(r1 + 0xc)"

    def check_lean(self, ops, checks):
        program = PacketTranslator("fixture", list(enumerate(ops))).translate()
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
        self.reject(self.prefix, ["if r3 > r2 goto +0x2", self.access])

    def test_guard_checks_wrong_offset(self):
        self.reject(self.prefix, ["if r3 > r2 goto +0x1",
                                  "w1 = *(u8 *)(r1 + 0xd)"])

    def test_unsupported_opcode(self):
        with self.assertRaisesRegex(ValueError, "instruction 4"):
            PacketTranslator("bad", list(enumerate(self.prefix + ["r3 *= 2"]))).translate()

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
