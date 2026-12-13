/* SPDX-License-Identifier: Apache-2.0 */
#include "flow16_receipt.h"
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>

typedef uint64_t u64;
#define __user
#define XPU_PD_NUM 2
#define XPUERR_INVALID_PARAM 1
#define XPUERR_NOIOC 2
#define READ_ONCE(x) (x)
#define LOGL2(...) ((void)0)
#define LOGW(...) ((void)0)
#define LOGI(...) ((void)0)

struct xpu_device;
struct xpu_ssedma {
    pthread_mutex_t lock;
    bool completion_unknown;
    struct flow16_receipt peer16;
};
struct xpu_pd {
    struct xpu_device *xdev;
    int devfile_id;
    struct xpu_ssedma ssedma;
};
struct xpu_device { struct xpu_pd xpd[2]; };
struct XPUMemcpyExIoctlArgs { u64 dest, src, size, time_ns; };

static bool kl1_p2p_strict16;
static bool kl1_p2p_direct;
static bool kl1_p2p_stub;
static int engine_error;
static bool read_fault, write_fault;
static unsigned dispatched, staged;

static void mutex_lock(pthread_mutex_t *lock) { assert(!pthread_mutex_lock(lock)); }
static void mutex_unlock(pthread_mutex_t *lock) { assert(!pthread_mutex_unlock(lock)); }
static bool copy_from_user(void *out, const void *in, size_t n) {
    if (!read_fault) memcpy(out, in, n);
    return read_fault;
}
static bool copy_to_user(void *out, const void *in, size_t n) {
    if (!write_fault) memcpy(out, in, n);
    return write_fault;
}
static int xpuhw_ssedma_peer_locked(struct xpu_ssedma *engine, u64 dst, u64 src, u64 size, u64 *cycles) {
    assert(pthread_mutex_trylock(&engine->lock) == EBUSY);
    assert(dst && src && size);
    ++dispatched;
    if (engine_error) engine->completion_unknown = true;
    else *cycles = 42;
    return engine_error;
}
static int kl1_dma_peer_to_peer(struct xpu_pd *src, struct xpu_pd *dst, u64 to, u64 from, u64 sz, u64 *cycles) {
    assert(src != dst && to && from && sz);
    ++staged;
    *cycles = 41;
    return 0;
}

#include "flow16_private.inc"

static struct XPUMemcpyExIoctlArgs peer_args(void) {
    return (struct XPUMemcpyExIoctlArgs){.src = 0x208001000ULL,
                                       .dest = 0x1000000608001000ULL, .size = 65536};
}

int main(void) {
    struct xpu_device card = {0};
    for (unsigned pd = 0; pd < 2; ++pd) {
        card.xpd[pd].xdev = &card;
        card.xpd[pd].devfile_id = pd;
        assert(!pthread_mutex_init(&card.xpd[pd].ssedma.lock, NULL));
        flow16_init(&card.xpd[pd].ssedma.peer16);
    }
    struct xpu_pd *source = &card.xpd[0];
    struct flow16_receipt *receipt = &source->ssedma.peer16;
    /* Legacy root switch can choose the established host staging route. */
    struct XPUMemcpyExIoctlArgs args = peer_args();
    assert(ioctl_memcpy_p2p_kl1(source, &args) == 0 && staged == 1 && !dispatched);
    kl1_p2p_strict16 = true;
    args = peer_args();
    assert(ioctl_memcpy_p2p_kl1(source, &args) == -EINVAL && staged == 1 && !dispatched);
    kl1_p2p_direct = true;
    kl1_p2p_stub = true;
    assert(ioctl_memcpy_p2p_kl1(source, &args) == -EINVAL && staged == 1 && !dispatched);
    kl1_p2p_stub = false;
    args.size = 4095;
    assert(ioctl_memcpy_p2p_kl1(source, &args) == -EINVAL && staged == 1 && !dispatched);
    args = peer_args();
    args.dest -= 0x400000000ULL;
    assert(ioctl_memcpy_p2p_kl1(source, &args) == -EINVAL && staged == 1 && !dispatched);
    read_fault = true;
    args = peer_args();
    assert(ioctl_memcpy_p2p_kl1(source, &args) == -EFAULT && staged == 1 && !dispatched);
    read_fault = false;
    assert(ioctl_memcpy_p2p_kl1(source, &args) == 0 && args.time_ns == 42);
    assert(dispatched == 1 && receipt->attempted == 1 && receipt->completed == 1);
    assert(receipt->bytes == 65536 && receipt->digest != FLOW16_SEED);
    write_fault = true;
    args = peer_args();
    assert(ioctl_memcpy_p2p_kl1(source, &args) == -EFAULT && dispatched == 2 && receipt->completed == 2);
    write_fault = false;
    args = peer_args();
    engine_error = -ETIMEDOUT;
    assert(ioctl_memcpy_p2p_kl1(source, &args) == -ETIMEDOUT);
    assert(staged == 1 && dispatched == 3 && receipt->attempted == 3 && receipt->completed == 2);
    assert(source->ssedma.completion_unknown);
    args = peer_args();
    engine_error = 0;
    assert(ioctl_memcpy_p2p_kl1(source, &args) == -EIO && dispatched == 3 && staged == 1);
    assert(receipt->attempted == 3 && receipt->completed == 2);
    puts("PASS exact Flow16 ioctl refusal, failed-copy retention and ordered engine receipts");
}
