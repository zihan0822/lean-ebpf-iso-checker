-- Generated from read13 in tests/xdp/packet_offsets/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def read13 : Program :=
  (.packetLoad 11 (.lit 13) 1 .exit)

end CompiledFixtures
