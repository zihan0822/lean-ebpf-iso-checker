-- Generated from get0 in tests/xdp/map_accesses/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def get0 : Program :=
  .lookup 0 (.lit 0) (.valueLoad 1 .exit) .exit

end CompiledFixtures
