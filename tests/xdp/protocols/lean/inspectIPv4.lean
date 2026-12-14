-- Generated from inspectIPv4 in tests/xdp/protocols/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def inspectIPv4 : Program :=
  (.packetCode [
    ⟨0, .load 4 2 1 (4)⟩,
    ⟨1, .load 4 1 1 (0)⟩,
    ⟨2, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨3, .alu .w64 .add 3 (.imm (14))⟩,
    ⟨4, .branch .w64 .gt 3 (.reg 2) 21⟩,
    ⟨5, .load 2 3 1 (12)⟩,
    ⟨6, .branch .w32 .ne 3 (.imm (8)) 21⟩,
    ⟨7, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨8, .alu .w64 .add 3 (.imm (15))⟩,
    ⟨9, .branch .w64 .gt 3 (.reg 2) 21⟩,
    ⟨10, .load 1 3 1 (14)⟩,
    ⟨11, .branch .w32 .ne 3 (.imm (69)) 21⟩,
    ⟨12, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨13, .alu .w64 .add 3 (.imm (24))⟩,
    ⟨14, .branch .w64 .gt 3 (.reg 2) 21⟩,
    ⟨15, .load 1 3 1 (23)⟩,
    ⟨16, .branch .w32 .ne 3 (.imm (17)) 21⟩,
    ⟨17, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨18, .alu .w64 .add 3 (.imm (38))⟩,
    ⟨19, .branch .w64 .gt 3 (.reg 2) 21⟩,
    ⟨20, .load 2 1 1 (36)⟩,
    ⟨21, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨22, .exit⟩])

end CompiledFixtures
