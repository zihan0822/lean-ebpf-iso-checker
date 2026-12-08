-- Generated from computed12 in tests/xdp/computed_offsets/programs.c
import XdpIsolation

open Xdp
namespace CompiledFixtures

def computed12 : Program :=
  (.assign 11 (.narrow .w32 (.lit 8))
    (.stackStore 4 (.narrow .w32 (.reg 11))
      (.assign 12 (.narrow .w32 (.lit 4))
        (.stackStore 8 (.narrow .w32 (.reg 12))
          (.stackLoad 13 4
            (.stackLoad 14 8
              (.assign 15 (.word .w32 .add (.reg 14) (.reg 13))
                (.packetLoad 16 (.word .w64 .add (.lit 0) (.reg 15)) 1 .exit))))))))

end CompiledFixtures
