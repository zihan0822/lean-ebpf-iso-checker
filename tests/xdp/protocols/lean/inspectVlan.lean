-- Generated from inspectVlan in tests/xdp/protocols/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def inspectVlan : Program :=
  (.packetCode [
    ⟨0, .load 4 2 1 (4)⟩,
    ⟨1, .load 4 1 1 (0)⟩,
    ⟨2, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨3, .alu .w64 .add 3 (.imm (14))⟩,
    ⟨4, .branch .w64 .gt 3 (.reg 2) 16⟩,
    ⟨5, .load 2 3 1 (12)⟩,
    ⟨6, .branch .w32 .ne 3 (.imm (129)) 16⟩,
    ⟨7, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨8, .alu .w64 .add 3 (.imm (16))⟩,
    ⟨9, .branch .w64 .gt 3 (.reg 2) 16⟩,
    ⟨10, .load 2 4 1 (14)⟩,
    ⟨11, .alu .w32 .band 4 (.imm (65295))⟩,
    ⟨12, .branch .w32 .ne 4 (.imm (25600)) 16⟩,
    ⟨13, .alu .w64 .add 1 (.imm (18))⟩,
    ⟨14, .branch .w64 .gt 1 (.reg 2) 16⟩,
    ⟨15, .load 2 1 3 (0)⟩,
    ⟨16, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨17, .exit⟩])

end CompiledFixtures
