/* SPDX-License-Identifier: Apache-2.0 */
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

typedef uint32_t u32;
typedef uint64_t u64;
typedef int64_t ktime_t;
#define __iomem
#define HZ 1000
#define XPUERR_INVALID_PARAM 1
#define XPUERR_TIMEOUT 2
#define XPUERR_UNEXPECT 3
#define READ_ONCE(x) (x)
#define LOGW(...) ((void)0)
#define LOGL2(...) ((void)0)
#define lockdep_assert_held(lock) assert((lock) == held)
#define low32(x) ((u32)(x))
#define high32(x) ((u32)((x) >> 32))
#define ssedma_regwl(base, reg, val) reg_writel((base) + (reg), (val))

struct xpu_ssedma {
    unsigned char *base;
    int channel;
    pthread_mutex_t lock;
    bool completion_unknown;
};

struct engine {
    struct xpu_ssedma dma;
    unsigned char registers[0x23000];
};

struct trial {
    struct engine *engine;
    pthread_barrier_t *announced, *barrier;
    bool expect_busy, legacy_entry, reschedule;
    ktime_t now, ready;
    u32 status, registers[8], data[8];
    unsigned reads, writes, shorts, longs, spins;
    int result;
    u64 cost;
};

static bool kl1_p2p_sse_short_poll;
static _Thread_local struct trial *active;
static _Thread_local pthread_mutex_t *held;
#define jiffies ((u64)(active->now / 1000))

static void sync_workers(pthread_barrier_t *barrier) {
    int result = pthread_barrier_wait(barrier);
    assert(result == 0 || result == PTHREAD_BARRIER_SERIAL_THREAD);
}

static bool need_resched(void) { return active->reschedule; }
static void cpu_relax(void) { ++active->spins; ++active->now; }
static ktime_t ktime_add_us(ktime_t start, int microseconds) { return start + microseconds; }
static ktime_t ktime_get(void) { return active->now; }
static bool ktime_before(ktime_t a, ktime_t b) { return a < b; }
static unsigned long get_cycles(void) { return (unsigned long)active->now * 100; }

static void usleep_range(unsigned minimum, unsigned maximum) {
    assert(minimum == 10 && (maximum == 25 || maximum == 1000));
    if (maximum == 25) ++active->shorts;
    else ++active->longs;
    active->now += maximum;
}

static void reg_writel(void *address, u32 value) {
    unsigned i = active->writes++;
    assert(i < 8);
    active->registers[i] = (unsigned char *)address - active->engine->registers;
    active->data[i] = value;
}

static u32 reg_readl(void *address) {
    struct engine *engine = active->engine;
    assert(address == engine->registers + 0x2000 + engine->dma.channel * 4);
    assert(active->writes == 8);
    if (++active->reads == 1) {
        if (active->announced) sync_workers(active->announced);
        if (active->barrier) sync_workers(active->barrier);
    }
    return active->now >= active->ready ? active->status : 0;
}

#include "reviewed_sse14.inc"

static const u64 destination = UINT64_C(0x600004000);
static const u64 origin = UINT64_C(0x200002000);
static const u64 length = 4096;
static const u64 untouched = 55;

static struct trial trial(struct engine *engine, ktime_t ready, u32 status) {
    return (struct trial){.engine = engine, .ready = ready, .status = status, .cost = untouched};
}

static void use(struct trial *t, bool valid_cost) {
    struct xpu_ssedma *dma = &t->engine->dma;
    if (t->expect_busy) {
        assert(pthread_mutex_trylock(&dma->lock) == EBUSY);
        sync_workers(t->barrier);
    }
    assert(pthread_mutex_lock(&dma->lock) == 0);
    active = t;
    held = &dma->lock;
    u64 *cost = valid_cost ? &t->cost : NULL;
    if (t->legacy_entry) t->result = xpuhw_ssedma_locked(dma, destination, origin, length, cost);
    else t->result = xpuhw_ssedma_peer_locked(dma, destination, origin, length, cost);
    held = NULL;
    active = NULL;
    assert(pthread_mutex_unlock(&dma->lock) == 0);
}

static void *worker(void *context) {
    use(context, true);
    return NULL;
}

static void engine_init(struct engine *engine, int channel) {
    engine->dma.base = engine->registers;
    engine->dma.channel = channel;
    assert(pthread_mutex_init(&engine->dma.lock, NULL) == 0);
}

static void mmio(struct trial *t) {
    const u32 offsets[] = {0, 4, 8, 12, 16, 20, 0, 20};
    const u32 values[] = {0, 0x4000, 6, 0x2000, 2, 4096, 1, 0};
    assert(t->writes == 8 && t->reads > 0);
    for (unsigned i = 0; i < 8; ++i) {
        assert(t->registers[i] == 0x20000 + 0x1000 * (u32)t->engine->dma.channel + offsets[i]);
        assert(t->data[i] == values[i]);
    }
}

static void no_mmio(const struct trial *t, int status) {
    assert(t->result == status && !t->writes && !t->reads && t->cost == untouched);
}

static void poll_modes(struct engine *engine) {
    struct trial t = trial(engine, 0, 1);
    use(&t, true);
    mmio(&t);
    assert(!t.result && t.reads == 1 && !t.shorts && !t.longs && !t.spins && !t.cost);
    t = trial(engine, 60, 1);
    use(&t, true);
    assert(!t.result && !t.spins && !t.shorts && t.longs == 1 && t.reads == 2);

    kl1_p2p_sse_short_poll = true;
    t = trial(engine, 12, 1);
    use(&t, true);
    assert(!t.result && t.spins == 12 && !t.shorts && !t.longs && t.cost == 1200);
    t = trial(engine, 12, 1);
    t.reschedule = true;
    use(&t, true);
    assert(!t.result && !t.spins && t.shorts == 1 && !t.longs && t.cost == 2500);
    t = trial(engine, 60, 1);
    t.legacy_entry = true;
    use(&t, true);
    assert(!t.result && !t.spins && !t.shorts && t.longs == 1 && t.cost == 100000);
    t = trial(engine, 2000, 1);
    use(&t, true);
    assert(!t.result && t.spins == 20 && t.shorts == 10 && t.longs == 2 && t.cost == 227000);
    t = trial(engine, 0, 1);
    use(&t, false);
    no_mmio(&t, -XPUERR_INVALID_PARAM);
    assert(!engine->dma.completion_unknown);
}

static void concurrent_channels(struct engine *failing, struct engine *healthy) {
    pthread_barrier_t at_poll;
    assert(pthread_barrier_init(&at_poll, NULL, 2) == 0);
    struct trial a = trial(failing, 61000000, 1), b = trial(healthy, 12, 1);
    a.barrier = b.barrier = &at_poll;
    pthread_t first, second;
    assert(pthread_create(&first, NULL, worker, &a) == 0);
    assert(pthread_create(&second, NULL, worker, &b) == 0);
    assert(pthread_join(first, NULL) == 0 && pthread_join(second, NULL) == 0);
    assert(pthread_barrier_destroy(&at_poll) == 0);
    mmio(&a);
    mmio(&b);
    assert(a.result == -XPUERR_TIMEOUT && a.now >= 60000000 && a.cost == untouched);
    assert(failing->dma.completion_unknown && !healthy->dma.completion_unknown);
    assert(!b.result && b.spins == 12 && b.cost == 1200);
    a = trial(failing, 0, 1);
    use(&a, true);
    no_mmio(&a, -XPUERR_UNEXPECT);
}

static void serialized_fault(struct engine *engine) {
    pthread_barrier_t announced, first_poll;
    assert(pthread_barrier_init(&announced, NULL, 2) == 0);
    assert(pthread_barrier_init(&first_poll, NULL, 2) == 0);
    struct trial a = trial(engine, 0, UINT32_MAX), b = trial(engine, 0, 1);
    a.announced = &announced;
    a.barrier = &first_poll;
    pthread_t first;
    assert(pthread_create(&first, NULL, worker, &a) == 0);
    /* Use blocking acquisition after observing ownership, then prove that
     * the uncertain completion rejects a valid subsequent request. */
    sync_workers(&announced);
    b.barrier = &first_poll;
    b.expect_busy = true;
    b.legacy_entry = true;
    use(&b, true);
    assert(pthread_join(first, NULL) == 0);
    assert(pthread_barrier_destroy(&announced) == 0);
    assert(pthread_barrier_destroy(&first_poll) == 0);
    mmio(&a);
    assert(a.result == -XPUERR_UNEXPECT && a.cost == untouched && engine->dma.completion_unknown);
    no_mmio(&b, -XPUERR_UNEXPECT);
}

int main(void) {
    struct engine failing = {0}, healthy = {0}, shared = {0}, clean = {0};
    engine_init(&failing, 0);
    engine_init(&healthy, 1);
    engine_init(&shared, 0);
    engine_init(&clean, 0);
    poll_modes(&failing);
    concurrent_channels(&failing, &healthy);
    serialized_fault(&shared);
    struct trial admitted = trial(&clean, 0, 1);
    use(&admitted, true);
    mmio(&admitted);
    assert(!admitted.result && !admitted.cost && !clean.dma.completion_unknown);
    assert(pthread_mutex_destroy(&failing.dma.lock) == 0);
    assert(pthread_mutex_destroy(&healthy.dma.lock) == 0);
    assert(pthread_mutex_destroy(&shared.dma.lock) == 0);
    assert(pthread_mutex_destroy(&clean.dma.lock) == 0);
    puts("PASS exact MMIO, bounded wait, shared-engine serialization, channel isolation and sticky hold");
}
