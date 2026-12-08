#pragma once

/* Self-contained XDP fixtures. data and data_end are the first two xdp_md fields. */
typedef unsigned int u32;
typedef unsigned char u8;
struct xdp_md { u32 data, data_end; };
#define SEC(name) __attribute__((section(name), used))
enum { XDP_PASS = 2 };
