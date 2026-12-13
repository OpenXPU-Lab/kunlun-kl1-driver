/* SPDX-License-Identifier: Apache-2.0 */
#include "flow16_receipt.h"
#include <assert.h>
#include <pthread.h>
#include <stdio.h>

struct engine {
    pthread_mutex_t lock;
    struct flow16_receipt transfer;
    unsigned domain;
};

struct call {
    struct engine *engine;
    unsigned repeats, successful;
};

static void *copies(void *argument)
{
    struct call *call = argument;
    struct engine *engine = call->engine;
    const flow16_u64 lower = 0x208001000ULL, upper = 0x608001000ULL;
    for (unsigned i = 0; i < call->repeats; ++i) {
        assert(!pthread_mutex_lock(&engine->lock));
        if (flow16_start(&engine->transfer, 65536)) {
            flow16_finish(&engine->transfer, engine->domain ? upper : lower,
                          engine->domain ? lower : upper, 65536);
            ++call->successful;
        }
        assert(!pthread_mutex_unlock(&engine->lock));
    }
    return NULL;
}

int main(void)
{
    struct engine a = { .lock = PTHREAD_MUTEX_INITIALIZER, .domain = 0 };
    struct engine b = { .lock = PTHREAD_MUTEX_INITIALIZER, .domain = 1 };
    flow16_init(&a.transfer);
    flow16_init(&b.transfer);
    struct call calls[] = {{&a, 10000, 0}, {&a, 10000, 0}, {&b, 10000, 0}};
    pthread_t threads[3];
    for (int i = 0; i < 3; ++i)
        assert(!pthread_create(&threads[i], NULL, copies, &calls[i]));
    for (int i = 0; i < 3; ++i) {
        assert(!pthread_join(threads[i], NULL));
        assert(calls[i].successful == calls[i].repeats);
    }
    assert(a.transfer.attempted == a.transfer.completed && a.transfer.completed == 20000);
    assert(b.transfer.attempted == b.transfer.completed && b.transfer.completed == 10000);
    assert(a.transfer.bytes == 20000ULL * 65536 && b.transfer.bytes == 10000ULL * 65536);
    assert(a.transfer.digest != b.transfer.digest);

    struct flow16_receipt x, y;
    flow16_init(&x);
    flow16_init(&y);
    assert(flow16_start(&x, 4096));
    flow16_finish(&x, 0x208001000ULL, 0x608001000ULL, 4096);
    assert(flow16_start(&x, 65536));
    flow16_finish(&x, 0x208041000ULL, 0x608041000ULL, 65536);
    assert(flow16_start(&y, 65536));
    flow16_finish(&y, 0x208041000ULL, 0x608041000ULL, 65536);
    assert(flow16_start(&y, 4096));
    flow16_finish(&y, 0x208001000ULL, 0x608001000ULL, 4096);
    assert(x.bytes == y.bytes && x.digest != y.digest);

    const flow16_u64 seal = x.digest;
    assert(flow16_start(&x, 4096)); /* No completion after simulated transfer failure. */
    assert(!flow16_start(&x, 4096));
    assert(x.attempted == 3 && x.completed == 2 && x.digest == seal);
    y.attempted = y.completed = ~(flow16_u64)0;
    assert(!flow16_start(&y, 4096));
    y.attempted = y.completed = 0;
    y.bytes = ~(flow16_u64)0 - 4095;
    assert(!flow16_start(&y, 4096));
    assert(!flow16_start(&y, 0));
    puts("PASS Flow16 ordered receipts, shared-engine serialization, independent engines and fault hold");
}
