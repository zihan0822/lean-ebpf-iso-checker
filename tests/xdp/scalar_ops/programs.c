#include "../fixture.h"

typedef unsigned short u16;
typedef unsigned long long u64;

SEC("xdp/bitOffset") int bitOffset(struct xdp_md *ctx) {
    volatile u32 value = 47, flag = 16;
    u32 offset = ((value & 15) | flag) ^ 19;
    volatile u8 *p = (void *)(unsigned long)ctx->data;
    p += offset;
    if ((void *)(p + 1) <= (void *)(unsigned long)ctx->data_end)
        (void)*p;
    return XDP_PASS;
}

SEC("xdp/shiftOffset") int shiftOffset(struct xdp_md *ctx) {
    volatile u64 value = 8, shift = 1;
    u64 offset = ((value * 3) << shift) >> 2;
    volatile u8 *p = (void *)(unsigned long)ctx->data;
    p += offset;
    if ((void *)(p + 1) <= (void *)(unsigned long)ctx->data_end)
        (void)*p;
    return XDP_PASS;
}

SEC("xdp/copyHalf") int copyHalf(struct xdp_md *ctx) {
    volatile u16 *p = (void *)(unsigned long)ctx->data;
    void *end = (void *)(unsigned long)ctx->data_end;
    if ((void *)(p + 7) <= end) {
        u16 value = p[6];
        if ((void *)(p + 17) <= end)
            p[16] = value;
    }
    return XDP_PASS;
}

char xdp_license[] SEC("license") = "GPL";
