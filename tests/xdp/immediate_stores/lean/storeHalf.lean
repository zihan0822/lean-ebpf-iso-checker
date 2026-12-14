-- Generated from storeHalf in tests/xdp/immediate_stores/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def storeHalf : Program :=
  (.packetCode [
    ⟨0, .load 4 2 1 (4)⟩,
    ⟨1, .load 4 1 1 (0)⟩,
    ⟨2, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨3, .alu .w64 .add 3 (.imm (20))⟩,
    ⟨4, .branch .w64 .gt 3 (.reg 2) 6⟩,
    ⟨5, .storeImm 2 1 (18) (65534)⟩,
    ⟨6, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨7, .exit⟩])

end CompiledFixtures
