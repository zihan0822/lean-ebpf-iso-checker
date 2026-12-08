-- Generated from read13 in tests/xdp/packet_offsets/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def read13 : Program :=
  (.packetCode [
    ⟨0, .load 4 2 1 (4)⟩,
    ⟨1, .load 4 1 1 (0)⟩,
    ⟨2, .alu .w64 .mov 3 (.reg 1)⟩,
    ⟨3, .alu .w64 .add 3 (.imm (14))⟩,
    ⟨4, .branch .w64 .gt 3 (.reg 2) 6⟩,
    ⟨5, .load 1 1 1 (13)⟩,
    ⟨6, .alu .w32 .mov 0 (.imm (2))⟩,
    ⟨7, .exit⟩])

end CompiledFixtures
