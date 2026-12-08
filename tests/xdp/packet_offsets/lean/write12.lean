-- Generated from write12 in tests/xdp/packet_offsets/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def write12 : Program :=
  (.packetCode [
    ⟨0, .load 4 2 1 (4)⟩,
    ⟨1, .load 4 1 1 (0)⟩,
    ⟨2, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨3, .alu .w64 .add 3 (.imm (13))⟩,
    ⟨4, .branch .w64 .gt 3 (.reg 2) 7⟩,
    ⟨5, .alu .w32 .mov 2 (.imm (1))⟩,
    ⟨6, .store 1 1 (12) 2⟩,
    ⟨7, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨8, .exit⟩])

end CompiledFixtures
