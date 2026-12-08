import subprocess
import unittest
from pathlib import Path

from packet import PacketTranslator


class PacketTranslationTests(unittest.TestCase):
    prefix = ["w2 = *(u32 *)(r1 + 0x4)", "w1 = *(u32 *)(r1 + 0x0)",
              "r3 = r1", "r3 += 0xd"]
    access = "w1 = *(u8 *)(r1 + 0xc)"

    def reject(self, prefix, body, pc):
        ops = prefix + body + ["w0 = 0x2", "exit"]
        with self.assertRaisesRegex(ValueError, f"bad instruction {pc} "):
            PacketTranslator("bad", list(enumerate(ops))).translate()

    def test_guard_targets_exit_instruction(self):
        self.reject(self.prefix, ["if r3 > r2 goto +0x2", self.access], 4)

    def test_guard_checks_wrong_offset(self):
        self.reject(self.prefix, ["if r3 > r2 goto +0x1",
                                  "w1 = *(u8 *)(r1 + 0xd)"], 5)

    def test_unsupported_opcode(self):
        self.reject(self.prefix, ["r3 *= 2"], 4)

    def test_scalar_used_as_pointer(self):
        self.reject(["w1 = 1"], [self.access], 1)

    def assert_reads_byte_12(self, setup):
        ops = self.prefix[:2] + setup + [
            "r3 = r1", "r3 += 0x1", "if r3 > r2 goto +0x1",
            "w1 = *(u8 *)(r1 + 0x0)", "w0 = 0x2", "exit",
        ]
        program = PacketTranslator("read", list(enumerate(ops))).translate()
        proof = ("import XdpIsolation\nopen Xdp\n"
                 f"example : summarize {{}} {program} = "
                 "some [(.read, .packet (some 12))] := by decide\n")
        result = subprocess.run(["lake", "env", "lean", "--stdin"], input=proof, text=True,
                                capture_output=True, cwd=Path(__file__).resolve().parents[3])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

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
                    ["*(u32 *)(r10 - 0x4) = w4"], 2)


if __name__ == "__main__":
    unittest.main()
