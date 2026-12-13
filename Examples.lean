import XdpIsolation

namespace Xdp.Examples

def countAt (key : Nat) : Program :=
  .packetLoad 0 (.lit 12) 2 (.put 0 (.lit key) (.reg 0) .exit)

example : Isolated (countAt 1) (countAt 2) := checkIsolation_sound _ _ (by decide)

def storeHeader : Program := .packetStore (.lit 12) 4 (.lit 0) .exit
def readLast : Program := .packetLoad 0 (.lit 15) 1 .exit

def input (packet : List UInt8) : State :=
  { regs := fun _ => 0, stack := fun _ => 0, packet, maps := fun _ _ => none }

example : checkIsolation storeHeader readLast = .possibleConflict := by decide
example : ¬ Isolated storeHeader readLast := by
  intro h
  exact h.1 (.packetByte 15)
    ⟨input (List.replicate 16 0), rfl, by decide⟩
    ⟨input (List.replicate 16 0), rfl, by decide⟩

def probe : Program := .lookup 3 (.lit 7) .exit .exit
def insert : Program := .put 3 (.lit 7) (.lit 1) .exit

example : checkIsolation probe insert = .possibleConflict := by decide
example : ¬ Isolated probe insert := by
  intro h
  exact h.2.1 (.mapEntry 3 7)
    ⟨input [], rfl, by decide⟩ ⟨input [], rfl, by decide⟩

/-- One-byte fixtures carry just the IPv4 protocol field. -/
def countProtocol (protocol : Nat) : Program :=
  .packetLoad 0 (.lit 0) 1 (.branchEq (.reg 0) (.lit protocol) insert .exit)

example : checkIsolation (countProtocol 6) (countProtocol 17) = .possibleConflict := by decide
example : ¬ Isolated (countProtocol 6) (countProtocol 17) := by
  intro h
  exact h.2.2 (.mapEntry 3 7)
    ⟨input [6], rfl, by decide⟩ ⟨input [17], rfl, by decide⟩

-- Dereferencing a saved map-value pointer uses the original key after reassignment.
def throughPointer : Program :=
  .assign 0 (.lit 7) (.lookup 3 (.reg 0) (.assign 0 (.lit 8) (.valueStore (.lit 9) .exit)) .exit)

example : checkIsolation throughPointer probe = .possibleConflict := by decide
example : checkIsolation throughPointer (.lookup 3 (.lit 8) .exit .exit) = .verified := by decide

-- Symbolic keys overlap constants in the same map, while distinct maps remain disjoint.
example : checkIsolation (.put 3 (.reg 0) (.lit 1) .exit) probe = .possibleConflict := by decide
example : checkIsolation (.put 4 (.reg 0) (.lit 1) .exit) probe = .verified := by decide

-- A failure preserves earlier events. An uncovered branch prevents certification.
example : trace (input []) (.put 1 (.lit 2) (.lit 3) readLast) = [entry .write 1 2] := by decide
example : checkIsolation (.branchEq (.reg 0) (.lit 1) .exit .unsupported) probe = .unknown := by decide
example : checkIsolation (.branchEq (.lit 0) (.lit 1) .unsupported .exit) probe = .verified := by decide

-- Full-word checks also observe high bits that a later narrow spill would discard.
example : symEval {} (.word .w64 .sub (.lit 0) (.lit 1)) = some (2^64 - 1) := by decide
example : symEval {} (.word .w64 .add (.lit (2^64 - 1)) (.lit 1)) = some 0 := by decide
example : symEval {} (.word .w32 .sub (.lit 0) (.lit 1)) = some (2^32 - 1) := by decide
example : symEval {} (.word .w32 .add (.lit (2^32 - 1)) (.lit 1)) = some 0 := by decide

-- The IPv4 header length is the low nibble of the first byte, in 4-byte units.
def afterIPv4Header : Program :=
  .packetLoad 0 (.lit 0) 1
    (.packetLoad 1 (.word .w32 .lsh (.word .w32 .band (.reg 0) (.lit 15)) (.lit 2)) 1 .exit)

example : trace (input (0x45 :: List.replicate 20 0)) afterIPv4Header =
    [⟨.read, .packetByte 0⟩, ⟨.read, .packetByte 20⟩] := by decide
example : summarize {} afterIPv4Header =
    some [(.read, .packet (some 0)), (.read, .packet none)] := by decide

-- An offset derived from an unconstrained scalar can overlap any packet byte.
example : checkIsolation (.packetLoad 1 (.word .w32 .add (.reg 4) (.lit 4)) 1 .exit)
    storeHeader = .possibleConflict := by decide

end Xdp.Examples
