#include "../fixture.h"

SEC("xdp/branchRead") int branchRead(struct xdp_md *ctx) {
    volatile u8 *p = (void *)(unsigned long)ctx->data;
    void *end = (void *)(unsigned long)ctx->data_end;
    if ((void *)(p + 1) > end)
        return XDP_PASS;
    volatile u32 offset;
    if (p[0] == 7)
        offset = 3;
    else
        offset = 5;
    p += offset;
    if ((void *)(p + 1) <= end)
        (void)*p;
    return XDP_PASS;
}

char xdp_license[] SEC("license") = "GPL";
