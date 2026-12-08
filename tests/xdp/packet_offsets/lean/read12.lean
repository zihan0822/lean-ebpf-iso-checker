-- Generated from read12 in tests/xdp/packet_offsets/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def read12 : Program :=
  (.packetLoad 11 (.lit 12) 1 .exit)

end CompiledFixtures
