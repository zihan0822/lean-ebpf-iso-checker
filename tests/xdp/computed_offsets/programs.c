#include "../fixture.h"

SEC("xdp/computed12") int computed12(struct xdp_md *ctx) {
    /* Keep both reloads observable when Clang optimizes the packet access. */
    volatile u32 base = 8, delta = 4;
    u32 offset = base + delta;
    volatile u8 *packet = (void *)(unsigned long)ctx->data;
    void *end = (void *)(unsigned long)ctx->data_end;
    packet += offset;
    if ((void *)(packet + 1) <= end)
        (void)*packet;
    return XDP_PASS;
}

char xdp_license[] SEC("license") = "GPL";
