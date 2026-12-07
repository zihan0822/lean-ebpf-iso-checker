import unittest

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

    def test_partial_overlap(self):
        self.reject(["r4 = 12", "*(u64 *)(r10 - 0x8) = r4"],
                    ["*(u32 *)(r10 - 0x4) = w4"], 2)


if __name__ == "__main__":
    unittest.main()
