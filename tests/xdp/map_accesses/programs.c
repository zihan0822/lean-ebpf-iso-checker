#include "../fixture.h"

/* One shared array map with two entries. Use BTF-style map declarations. */
struct {
    int (*type)[2]; /* BPF_MAP_TYPE_ARRAY */
    int (*max_entries)[2];
    u32 *key;
    u32 *value;
} counters SEC(".maps");

static void *(*const lookup)(void *, const void *) = (void *)1;

#define MAP_PROGRAM(name, index, access)                           \
    SEC("xdp/" #name) int name(struct xdp_md *ctx) {                \
        u32 key = index;                                           \
        volatile u32 *value = lookup(&counters, &key);             \
        if (value) { access; }                                     \
        return XDP_PASS;                                           \
    }

MAP_PROGRAM(set0, 0, *value = 1)
MAP_PROGRAM(get0, 0, (void)*value)
MAP_PROGRAM(set1, 1, *value = 1)

char xdp_license[] SEC("license") = "GPL";
