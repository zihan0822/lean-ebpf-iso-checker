-- Generated from branchRead in tests/xdp/branches/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def branchRead : Program :=
  (.packetCode [
    ⟨0, .load 4 2 1 (4)⟩,
    ⟨1, .load 4 1 1 (0)⟩,
    ⟨2, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨3, .alu .w64 .add 3 (.imm (1))⟩,
    ⟨4, .branch .w64 .gt 3 (.reg 2) 16⟩,
    ⟨5, .load 1 4 1 (0)⟩,
    ⟨6, .alu .w32 .mov 3 (.imm (3))⟩,
    ⟨7, .branch .w32 .eq 4 (.imm (7)) 9⟩,
    ⟨8, .alu .w32 .mov 3 (.imm (5))⟩,
    ⟨9, .store 4 10 (-4) 3⟩,
    ⟨10, .load 4 3 10 (-4)⟩,
    ⟨11, .alu .w64 .add 1 (.reg 3)⟩,
    ⟨12, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨13, .alu .w64 .add 3 (.imm (1))⟩,
    ⟨14, .branch .w64 .gt 3 (.reg 2) 16⟩,
    ⟨15, .load 1 1 1 (0)⟩,
    ⟨16, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨17, .exit⟩])

end CompiledFixtures
