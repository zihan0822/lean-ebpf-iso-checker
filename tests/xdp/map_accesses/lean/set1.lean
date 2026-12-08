-- Generated from set1 in tests/xdp/map_accesses/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def set1 : Program :=
  .lookup 0 (.lit 1) (.valueStore (.lit 1) .exit) .exit

end CompiledFixtures
