-- Generated from bitOffset in tests/xdp/scalar_ops/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def bitOffset : Program :=
  (.packetCode [
    ⟨0, .alu .w32 .mov 2 (.imm (47))⟩,
    ⟨1, .store 4 10 (-4) 2⟩,
    ⟨2, .alu .w32 .mov 2 (.imm (16))⟩,
    ⟨3, .store 4 10 (-8) 2⟩,
    ⟨4, .load 4 3 10 (-4)⟩,
    ⟨5, .alu .w32 .band 3 (.imm (15))⟩,
    ⟨6, .load 4 2 10 (-8)⟩,
    ⟨7, .alu .w32 .bor 3 (.reg 2)⟩,
    ⟨8, .alu .w32 .xor 3 (.imm (19))⟩,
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
