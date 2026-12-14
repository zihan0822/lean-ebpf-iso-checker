-- Generated from copyHalf in tests/xdp/scalar_ops/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def copyHalf : Program :=
  (.packetCode [
    ⟨0, .load 4 2 1 (4)⟩,
    ⟨1, .load 4 1 1 (0)⟩,
    ⟨2, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨3, .alu .w64 .add 3 (.imm (14))⟩,
    ⟨4, .branch .w64 .gt 3 (.reg 2) 10⟩,
    ⟨5, .load 2 3 1 (12)⟩,
    ⟨6, .alu .w64 .mov 4 (.reg 1)⟩,
    ⟨7, .alu .w64 .add 4 (.imm (34))⟩,
    ⟨8, .branch .w64 .gt 4 (.reg 2) 10⟩,
    ⟨9, .store 2 1 (32) 3⟩,
    ⟨10, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨11, .exit⟩])

end CompiledFixtures
