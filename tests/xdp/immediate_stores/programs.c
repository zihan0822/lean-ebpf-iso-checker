#include "../fixture.h"

#define STORE(name, type, offset)                                    \
    SEC("xdp/" #name) int name(struct xdp_md *ctx) {                 \
        u8 *p = (void *)(unsigned long)ctx->data;                    \
        void *end = (void *)(unsigned long)ctx->data_end;            \
        if ((void *)(p + offset + sizeof(type)) <= end)              \
            *(type *)(p + offset) = -2;                              \
        return XDP_PASS;                                             \
    }

STORE(storeByte, u8, 16)
STORE(storeHalf, unsigned short, 18)
STORE(storeWord, u32, 20)
STORE(storeDouble, unsigned long long, 24)

char xdp_license[] SEC("license") = "GPL";
