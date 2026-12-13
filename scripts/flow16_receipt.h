/* SPDX-License-Identifier: Apache-2.0 */
#ifndef K2RT_FLOW16_RECEIPT_H
#define K2RT_FLOW16_RECEIPT_H

#ifdef __KERNEL__
#include <linux/types.h>
typedef u64 flow16_u64;
#else
#include <stdbool.h>
#include <stdint.h>
typedef uint64_t flow16_u64;
#endif

#define FLOW16_SEED 0xcbf29ce484222325ULL
#define FLOW16_FACTOR 0x100000001b3ULL

struct flow16_receipt {
    flow16_u64 attempted, completed, bytes, digest;
};

static inline void flow16_init(struct flow16_receipt *receipt)
{
    *receipt = (struct flow16_receipt){ .digest = FLOW16_SEED };
}

static inline flow16_u64 flow16_mix(flow16_u64 state, flow16_u64 value)
{
    return (state ^ value) * FLOW16_FACTOR;
}

/* The caller's engine mutex covers start, actual completion and publication. */
static inline bool flow16_start(struct flow16_receipt *receipt, flow16_u64 bytes)
{
    const flow16_u64 maximum = ~(flow16_u64)0;
    if (!bytes || receipt->attempted != receipt->completed ||
        receipt->attempted == maximum || bytes > maximum - receipt->bytes)
        return false;
    ++receipt->attempted;
    return true;
}

static inline void flow16_finish(struct flow16_receipt *receipt, flow16_u64 source,
                                 flow16_u64 destination, flow16_u64 bytes)
{
    flow16_u64 digest = flow16_mix(receipt->digest, ++receipt->completed);
    digest = flow16_mix(digest, source);
    digest = flow16_mix(digest, destination);
    receipt->bytes += bytes;
    receipt->digest = flow16_mix(digest, bytes);
}

#endif
