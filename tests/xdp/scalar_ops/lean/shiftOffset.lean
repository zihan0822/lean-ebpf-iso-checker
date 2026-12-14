-- Generated from shiftOffset in tests/xdp/scalar_ops/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def shiftOffset : Program :=
  (.packetCode [
    ⟨0, .alu .w64 .mov 2 (.imm (8))⟩,
    ⟨1, .store 8 10 (-8) 2⟩,
    ⟨2, .alu .w64 .mov 2 (.imm (1))⟩,
    ⟨3, .store 8 10 (-16) 2⟩,
    ⟨4, .load 8 3 10 (-8)⟩,
    ⟨5, .alu .w64 .mul 3 (.imm (3))⟩,
    ⟨6, .load 8 2 10 (-16)⟩,
    ⟨7, .alu .w64 .lsh 3 (.reg 2)⟩,
    ⟨8, .alu .w64 .rsh 3 (.imm (2))⟩,
    ⟨9, .load 4 2 1 (0)⟩,
    ⟨10, .alu .w64 .add 2 (.reg 3)⟩,
    ⟨11, .alu .w64 .mov 3 (.reg 2)⟩,
    ⟨12, .alu .w64 .add 3 (.imm (1))⟩,
    ⟨13, .load 4 1 1 (4)⟩,
    ⟨14, .branch .w64 .gt 3 (.reg 1) 16⟩,
    ⟨15, .load 1 1 2 (0)⟩,
    ⟨16, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨17, .exit⟩])

end CompiledFixtures
