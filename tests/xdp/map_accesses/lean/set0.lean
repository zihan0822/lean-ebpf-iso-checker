-- Generated from set0 in tests/xdp/map_accesses/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def set0 : Program :=
  .lookup 0 (.lit 0) (.valueStore (.lit 1) .exit) .exit

end CompiledFixtures
