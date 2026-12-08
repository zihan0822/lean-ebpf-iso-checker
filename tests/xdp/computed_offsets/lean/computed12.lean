-- Generated from computed12 in tests/xdp/computed_offsets/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def computed12 : Program :=
  (.packetCode [
    ⟨0, .alu .w32 .mov 2 (.imm (8))⟩,
    ⟨1, .store 4 10 (-4) 2⟩,
    ⟨2, .alu .w32 .mov 2 (.imm (4))⟩,
    ⟨3, .store 4 10 (-8) 2⟩,
    ⟨4, .load 4 2 10 (-4)⟩,
    ⟨5, .load 4 3 10 (-8)⟩,
    ⟨6, .alu .w32 .add 3 (.reg 2)⟩,
    ⟨7, .load 4 2 1 (0)⟩,
    ⟨8, .alu .w64 .add 2 (.reg 3)⟩,
    ⟨9, .alu .w64 .mov 3 (.reg 2)⟩,
    ⟨10, .alu .w64 .add 3 (.imm (1))⟩,
    ⟨11, .load 4 1 1 (4)⟩,
    ⟨12, .branch .w64 .gt 3 (.reg 1) 14⟩,
    ⟨13, .load 1 1 2 (0)⟩,
    ⟨14, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨15, .exit⟩])

end CompiledFixtures
