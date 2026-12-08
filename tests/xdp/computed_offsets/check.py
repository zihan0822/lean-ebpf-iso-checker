"""Check that both stack reloads contribute to computed12's packet address."""
import re


def dependency_checks(dump, translate):
    # Keep instruction positions and destination registers intact. Replacing one
    # reload at a time lets Lean observe its contribution at the packet access.
    reload = re.compile(r"^(\s*\d+:\s+)([rw]\d+) = \*\(u32 \*\)\(r10 - (0x[0-9a-f]+|\d+)\)$", re.M)
    matches = list(reload.finditer(dump))
    if len(matches) != 2 or matches[0][3] == matches[1][3]:
        raise ValueError("computed12 must reload two distinct volatile stack locals")

    def variant(replacements):
        changed = dump
        for match, value in reversed(list(zip(matches, replacements))):
            if value is not None:
                changed = changed[:match.start()] + f"{match[1]}{match[2]} = {value}" + changed[match.end():]
        return translate(changed, {"computed12"})["computed12"]

    return [
        f"def firstZero : Program := {variant((0, None))}",
        f"def secondZero : Program := {variant((None, 0))}",
        f"def threePlusSeven : Program := {variant((3, 7))}",
        "def readsByte (p : Program) (n : Nat) := trace witness p == [⟨.read, .packetByte n⟩]",
        "example : (readsByte firstZero 4 && readsByte secondZero 8) ||",
        "          (readsByte firstZero 8 && readsByte secondZero 4) := by decide",
        "example : readsByte threePlusSeven 10 := by decide",
    ]
