#include "../fixture.h"

typedef unsigned short u16;
#define NET16(x) __builtin_bswap16((u16)(x))

SEC("xdp/inspectVlan") int inspectVlan(struct xdp_md *ctx) {
    volatile u8 *p = (void *)(unsigned long)ctx->data;
    void *end = (void *)(unsigned long)ctx->data_end;
    if ((void *)(p + 14) > end || *(volatile u16 *)(p + 12) != NET16(0x8100))
        return XDP_PASS;
    if ((void *)(p + 16) > end)
        return XDP_PASS;
    u16 tag = *(volatile u16 *)(p + 14);
    if ((tag & NET16(0x0fff)) == NET16(100) && (void *)(p + 18) <= end)
        (void)*(volatile u16 *)(p + 16);
    return XDP_PASS;
}

SEC("xdp/rewriteVlan") int rewriteVlan(struct xdp_md *ctx) {
    volatile u8 *p = (void *)(unsigned long)ctx->data;
    void *end = (void *)(unsigned long)ctx->data_end;
    if ((void *)(p + 14) > end || *(volatile u16 *)(p + 12) != NET16(0x8100))
        return XDP_PASS;
    /* Replace the entire tag, clearing priority and drop eligibility. */
    if ((void *)(p + 16) <= end)
        *(volatile u16 *)(p + 14) = NET16(200);
    return XDP_PASS;
}

SEC("xdp/inspectIPv4") int inspectIPv4(struct xdp_md *ctx) {
    volatile u8 *p = (void *)(unsigned long)ctx->data;
    void *end = (void *)(unsigned long)ctx->data_end;
    if ((void *)(p + 14) > end || *(volatile u16 *)(p + 12) != NET16(0x0800))
        return XDP_PASS;
    if ((void *)(p + 15) > end || p[14] != 0x45)
        return XDP_PASS;
    if ((void *)(p + 24) > end || p[23] != 17)
        return XDP_PASS;
    /* Destination port position for unfragmented UDP with no IPv4 options. */
    if ((void *)(p + 38) <= end)
        (void)*(volatile u16 *)(p + 36);
    return XDP_PASS;
}

char xdp_license[] SEC("license") = "GPL";
