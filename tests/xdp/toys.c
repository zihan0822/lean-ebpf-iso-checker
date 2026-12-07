/* Self-contained XDP fixtures. data and data_end are the first two xdp_md fields. */
typedef unsigned int u32;
typedef unsigned char u8;
struct xdp_md { u32 data, data_end; };
#define SEC(name) __attribute__((section(name), used))
enum { XDP_PASS = 2 };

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
