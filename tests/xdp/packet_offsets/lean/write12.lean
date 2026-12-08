-- Generated from write12 in tests/xdp/packet_offsets/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def write12 : Program :=
  (.assign 11 (.narrow .w32 (.lit 1))
    (.packetStore (.lit 12) 1 (.reg 11) .exit))

end CompiledFixtures
