#include "../fixture.h"

#define PACKET_PROGRAM(name, offset, access)                         \
    SEC("xdp/" #name) int name(struct xdp_md *ctx) {                 \
        volatile u8 *p = (void *)(unsigned long)ctx->data;           \
        void *end = (void *)(unsigned long)ctx->data_end;            \
        if ((void *)(p + (offset) + 1) <= end) { access; }           \
        return XDP_PASS;                                             \
    }

PACKET_PROGRAM(read12, 12, (void)p[12])
PACKET_PROGRAM(alsoRead12, 12, (void)p[12])
PACKET_PROGRAM(read13, 13, (void)p[13])
PACKET_PROGRAM(write12, 12, p[12] = 1)
PACKET_PROGRAM(write13, 13, p[13] = 1)

char xdp_license[] SEC("license") = "GPL";
