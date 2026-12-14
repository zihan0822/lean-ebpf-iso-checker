-- Generated from rewriteVlan in tests/xdp/protocols/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def rewriteVlan : Program :=
  (.packetCode [
    ⟨0, .load 4 2 1 (4)⟩,
    ⟨1, .load 4 3 1 (0)⟩,
    ⟨2, .alu .w64 .mov 1 (.reg 3)⟩,
    ⟨3, .alu .w64 .add 1 (.imm (14))⟩,
    ⟨4, .branch .w64 .gt 1 (.reg 2) 11⟩,
    ⟨5, .load 2 4 3 (12)⟩,
    ⟨6, .branch .w32 .ne 4 (.imm (129)) 11⟩,
    ⟨7, .alu .w64 .add 3 (.imm (16))⟩,
    ⟨8, .branch .w64 .gt 3 (.reg 2) 11⟩,
    ⟨9, .alu .w32 .mov 2 (.imm (51200))⟩,
    ⟨10, .store 2 1 (0) 2⟩,
    ⟨11, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨12, .exit⟩])

end CompiledFixtures
