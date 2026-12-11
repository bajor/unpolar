// Experiment 33.5: can the capture tokenizer sit beside the loaded engine?
//
// One process: load pico-t, create its context and decode one item, then load
// pico's vocabulary alone as the capture tokenizer candidate, and check that it
// returns the reference token ids of the TOK-01 fixtures. Footprints are the
// kernel ledger peak, as the device protocol requires (29.8).
#include <mach/mach.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "llama.h"
#import <Foundation/Foundation.h>

#define MAX_IDS 4096
#define MAX_ROWS 64

static FILE *g_out = NULL;
static const char *g_case = "tokbeside";
static const char *g_run = "unspecified";

static void footprint(uint64_t *current, uint64_t *peak, uint64_t *remaining) {
    task_vm_info_data_t info = {0};
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&info, &count) != KERN_SUCCESS) {
        *current = *peak = *remaining = 0;
        return;
    }
    *current = info.phys_footprint;
    *peak = info.ledger_phys_footprint_peak;
    *remaining = info.limit_bytes_remaining;
}

// On a device the process runs inside its container, so a relative path is
// resolved against it, exactly as probe.c does.
static const char *resolve_path(const char *path) {
    static char buffers[8][1024];
    static int next = 0;
    if (path == NULL || path[0] == '/') return path;
    const char *home = getenv("HOME");
    if (home == NULL) return path;
    char *buffer = buffers[next++ % 8];
    snprintf(buffer, 1024, "%s/%s", home, path);
    return buffer;
}

static double now_ms(void) {
    struct timespec moment;
    clock_gettime(CLOCK_MONOTONIC, &moment);
    return (double)moment.tv_sec * 1000.0 + (double)moment.tv_nsec / 1e6;
}

static void emit(const char *event, const char *format, ...) {
    uint64_t current = 0, peak = 0, remaining = 0;
    footprint(&current, &peak, &remaining);
    fprintf(g_out, "{\"event\":\"%s\",\"run\":\"%s\",\"case\":\"%s\",\"phys_footprint\":%llu,"
                   "\"ledger_phys_footprint_peak\":%llu,\"limit_bytes_remaining\":%llu,"
                   "\"monotonic_ms\":%.3f",
            event, g_run, g_case, (unsigned long long)current,
            (unsigned long long)peak, (unsigned long long)remaining, now_ms());
    if (format != NULL) {
        va_list arguments;
        va_start(arguments, format);
        fputc(',', g_out);
        vfprintf(g_out, format, arguments);
        va_end(arguments);
    }
    fputs("}\n", g_out);
    fflush(g_out);
}

typedef struct {
    char item[32];
    char filter[48];
    llama_token whole[MAX_IDS];
    int whole_count;
    char *prompt;
} row;

static row g_rows[MAX_ROWS];
static int g_row_count = 0;

static int parse_ids(const char *text, llama_token *out, int limit) {
    int count = 0;
    const char *cursor = text;
    while (*cursor != '\0' && count < limit) {
        char *end = NULL;
        long value = strtol(cursor, &end, 10);
        if (end == cursor) break;
        out[count++] = (llama_token)value;
        cursor = (*end == ',') ? end + 1 : end;
    }
    return count;
}

static char *unescape(const char *source) {
    size_t length = strlen(source);
    char *result = (char *)malloc(length + 1);
    size_t written = 0;
    for (size_t index = 0; index < length; index++) {
        if (source[index] == '\\' && index + 1 < length) {
            char next = source[++index];
            result[written++] = next == 'n' ? '\n' : next == 't' ? '\t'
                              : next == 'r' ? '\r' : next;
        } else {
            result[written++] = source[index];
        }
    }
    result[written] = '\0';
    return result;
}

static bool load_rows(const char *path) {
    FILE *file = fopen(path, "r");
    if (file == NULL) return false;
    char *line = NULL;
    size_t capacity = 0;
    ssize_t length = 0;
    while ((length = getline(&line, &capacity, file)) > 0 && g_row_count < MAX_ROWS) {
        if (length > 0 && line[length - 1] == '\n') line[length - 1] = '\0';
        char *fields[12] = {0};
        int count = 0;
        char *cursor = line;
        while (count < 12) {
            fields[count++] = cursor;
            char *tab = strchr(cursor, '\t');
            if (tab == NULL) break;
            *tab = '\0';
            cursor = tab + 1;
        }
        if (count < 12) continue;
        row *entry = &g_rows[g_row_count++];
        snprintf(entry->item, sizeof(entry->item), "%s", fields[0]);
        snprintf(entry->filter, sizeof(entry->filter), "%s", fields[1]);
        entry->whole_count = parse_ids(fields[10], entry->whole, MAX_IDS);
        entry->prompt = unescape(fields[11]);
    }
    free(line);
    fclose(file);
    return g_row_count > 0;
}

int main(int argc, char **argv) {
    const char *engine_path = NULL, *vocab_path = NULL;
    const char *engine_fixtures = NULL, *vocab_fixtures = NULL, *out_path = NULL;
    const char *tokenizer_json = NULL, *candidate = "a";
    int n_ctx = 1024, n_batch = 512, n_ubatch = 64, threads = 4;
    for (int index = 1; index < argc; index++) {
        const char *flag = argv[index];
        bool value = index + 1 < argc;
        if (strcmp(flag, "--engine-model") == 0 && value) engine_path = argv[++index];
        else if (strcmp(flag, "--vocab-model") == 0 && value) vocab_path = argv[++index];
        else if (strcmp(flag, "--engine-fixtures") == 0 && value) engine_fixtures = argv[++index];
        else if (strcmp(flag, "--vocab-fixtures") == 0 && value) vocab_fixtures = argv[++index];
        else if (strcmp(flag, "--out") == 0 && value) out_path = argv[++index];
        else if (strcmp(flag, "--tokenizer-json") == 0 && value) tokenizer_json = argv[++index];
        else if (strcmp(flag, "--candidate") == 0 && value) candidate = argv[++index];
        else if (strcmp(flag, "--case") == 0 && value) g_case = argv[++index];
        else if (strcmp(flag, "--run") == 0 && value) g_run = argv[++index];
        else if (strcmp(flag, "--n-ctx") == 0 && value) n_ctx = atoi(argv[++index]);
        else if (strcmp(flag, "--n-ubatch") == 0 && value) n_ubatch = atoi(argv[++index]);
        else if (strcmp(flag, "--threads") == 0 && value) threads = atoi(argv[++index]);
    }
    engine_path = resolve_path(engine_path);
    vocab_path = resolve_path(vocab_path);
    engine_fixtures = resolve_path(engine_fixtures);
    vocab_fixtures = resolve_path(vocab_fixtures);
    out_path = resolve_path(out_path);
    tokenizer_json = resolve_path(tokenizer_json);
    g_out = out_path ? fopen(out_path, "w") : stdout;
    if (g_out == NULL) { fprintf(stderr, "cannot write %s\n", out_path); return 1; }
    llama_log_set(NULL, NULL);  // the measurement is the footprint, not the log
    emit("start", "\"engine\":\"%s\",\"vocab\":\"%s\",\"n_ctx\":%d,\"n_ubatch\":%d",
         engine_path ? engine_path : "", vocab_path ? vocab_path : "", n_ctx, n_ubatch);

    ggml_backend_load_all();
    emit("backend-ready", NULL);

    struct llama_model_params model_params = llama_model_default_params();
    model_params.n_gpu_layers = 0;
    model_params.load_mode = LLAMA_LOAD_MODE_MMAP;  // as probe.c loads it
    model_params.lazy_mode = LLAMA_LAZY_MODE_OFF;
    model_params.use_extra_bufts = false;  // repacking copies the weights out of the mapping
    struct llama_model *engine = llama_model_load_from_file(engine_path, model_params);
    if (engine == NULL) { emit("engine-load-failed", NULL); return 1; }
    emit("engine-loaded", "\"n_vocab\":%d", llama_vocab_n_tokens(llama_model_get_vocab(engine)));

    struct llama_context_params context_params = llama_context_default_params();
    context_params.n_ctx = (uint32_t)n_ctx;
    context_params.n_batch = (uint32_t)n_batch;
    context_params.n_ubatch = (uint32_t)n_ubatch;
    context_params.n_seq_max = 2;
    context_params.n_outputs_max = 2;
    context_params.n_threads = threads;
    context_params.n_threads_batch = threads;
    context_params.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_DISABLED;
    struct llama_context *ctx = llama_init_from_model(engine, context_params);
    if (ctx == NULL) { emit("context-failed", NULL); return 1; }
    emit("context-created", "\"n_ctx_actual\":%u", llama_n_ctx(ctx));

    if (engine_fixtures != NULL && load_rows(engine_fixtures)) {
        emit("engine-fixtures-loaded", "\"count\":%d", g_row_count);
        row *first = &g_rows[0];
        int decoded = 0;
        double started = now_ms();
        while (decoded < first->whole_count) {
            int size = first->whole_count - decoded;
            if (size > n_ubatch) size = n_ubatch;
            struct llama_batch batch = llama_batch_get_one(first->whole + decoded, size);
            if (llama_decode(ctx, batch) != 0) { emit("decode-failed", "\"at\":%d", decoded); break; }
            decoded += size;
        }
        emit("item-decoded", "\"tokens\":%d,\"decode_ms\":%.3f", decoded, now_ms() - started);
        g_row_count = 0;  // the engine rows are done; the vocabulary check reloads
    }

    // Candidate B and C: a tokenizer built in the app from pico's
    // tokenizer.json, which is what a Swift BPE tokenizer would have to hold.
    // B keeps Foundation objects; C keeps one UTF-8 blob with offsets and a
    // merge-rank table, the compact form a careful implementation would use.
    if (tokenizer_json != NULL) {
        @autoreleasepool {
            NSData *data = [NSData dataWithContentsOfFile:@(tokenizer_json)];
            if (data == nil) { emit("tokenizer-json-unreadable", NULL); return 1; }
            emit("tokenizer-json-read", "\"bytes\":%llu", (unsigned long long)data.length);
            NSError *error = nil;
            NSDictionary *parsed = [NSJSONSerialization JSONObjectWithData:data options:0 error:&error];
            if (parsed == nil) { emit("tokenizer-json-parse-failed", NULL); return 1; }
            NSDictionary *model = parsed[@"model"];
            NSDictionary *vocabulary = model[@"vocab"];
            NSArray *merges = model[@"merges"];
            emit("tokenizer-json-parsed", "\"tokens\":%lu,\"merges\":%lu",
                 (unsigned long)vocabulary.count, (unsigned long)merges.count);
            if (strcmp(candidate, "b") == 0) {
                // Keep only the two maps a tokenizer needs, and drop the parse.
                NSMutableDictionary *tokenToId = [NSMutableDictionary dictionaryWithCapacity:vocabulary.count];
                [vocabulary enumerateKeysAndObjectsUsingBlock:^(id key, id value, BOOL *stop) {
                    tokenToId[[key copy]] = value;
                }];
                NSMutableDictionary *mergeRank = [NSMutableDictionary dictionaryWithCapacity:merges.count];
                NSUInteger rank = 0;
                for (id entry in merges) {
                    NSString *pair = [entry isKindOfClass:NSArray.class]
                        ? [(NSArray *)entry componentsJoinedByString:@" "] : entry;
                    mergeRank[[pair copy]] = @(rank++);
                }
                parsed = nil; data = nil; vocabulary = nil; merges = nil; model = nil;
                emit("candidate-b-resident", "\"tokens\":%lu,\"merges\":%lu",
                     (unsigned long)tokenToId.count, (unsigned long)mergeRank.count);
                (void)tokenToId[@"a"]; (void)mergeRank[@"a b"];  // keep both alive
            } else if (strcmp(candidate, "c") == 0) {
                size_t blob_size = 0;
                for (NSString *token in vocabulary) blob_size += token.length * 4 + 1;
                char *blob = (char *)malloc(blob_size);
                uint32_t *offsets = (uint32_t *)malloc(sizeof(uint32_t) * (vocabulary.count + 1));
                int32_t *ids = (int32_t *)malloc(sizeof(int32_t) * vocabulary.count);
                size_t written = 0, index = 0;
                for (NSString *token in vocabulary) {
                    const char *utf8 = token.UTF8String;
                    size_t length = strlen(utf8) + 1;
                    memcpy(blob + written, utf8, length);
                    offsets[index] = (uint32_t)written;
                    ids[index] = [vocabulary[token] intValue];
                    written += length;
                    index++;
                }
                offsets[index] = (uint32_t)written;
                size_t merge_bytes = 0;
                char *merge_blob = (char *)malloc(merges.count * 32);
                for (id entry in merges) {
                    NSString *pair = [entry isKindOfClass:NSArray.class]
                        ? [(NSArray *)entry componentsJoinedByString:@" "] : entry;
                    const char *utf8 = pair.UTF8String;
                    size_t length = strlen(utf8) + 1;
                    if (merge_bytes + length > merges.count * 32) break;
                    memcpy(merge_blob + merge_bytes, utf8, length);
                    merge_bytes += length;
                }
                parsed = nil; data = nil; vocabulary = nil; merges = nil; model = nil;
                emit("candidate-c-resident", "\"blob_bytes\":%llu,\"merge_bytes\":%llu",
                     (unsigned long long)written, (unsigned long long)merge_bytes);
                (void)blob[0]; (void)offsets[0]; (void)ids[0]; (void)merge_blob[0];
            }
        }
        emit("end", NULL);
        return 0;
    }

    // The capture tokenizer candidate: pico's whole vocabulary, no weights.
    struct llama_model_params vocab_params = llama_model_default_params();
    vocab_params.n_gpu_layers = 0;
    vocab_params.vocab_only = true;
    vocab_params.load_mode = LLAMA_LOAD_MODE_MMAP;
    vocab_params.lazy_mode = LLAMA_LAZY_MODE_OFF;
    vocab_params.use_extra_bufts = false;
    uint64_t before_current = 0, before_peak = 0, before_remaining = 0;
    footprint(&before_current, &before_peak, &before_remaining);
    double started = now_ms();
    struct llama_model *tokenizer = llama_model_load_from_file(vocab_path, vocab_params);
    double load_ms = now_ms() - started;
    if (tokenizer == NULL) { emit("vocab-load-failed", NULL); return 1; }
    uint64_t after_current = 0, after_peak = 0, after_remaining = 0;
    footprint(&after_current, &after_peak, &after_remaining);
    const struct llama_vocab *vocab = llama_model_get_vocab(tokenizer);
    emit("vocab-loaded", "\"n_vocab\":%d,\"load_ms\":%.3f,\"vocab_cost_bytes\":%lld",
         llama_vocab_n_tokens(vocab), load_ms,
         (long long)after_current - (long long)before_current);

    if (vocab_fixtures != NULL && load_rows(vocab_fixtures)) {
        emit("vocab-fixtures-loaded", "\"count\":%d", g_row_count);
        int equal = 0, checked = 0;
        for (int index = 0; index < g_row_count; index++) {
            row *entry = &g_rows[index];
            llama_token produced[MAX_IDS];
            int count = llama_tokenize(vocab, entry->prompt, (int32_t)strlen(entry->prompt),
                                       produced, MAX_IDS, false, true);
            bool same = count == entry->whole_count;
            int first_difference = -1;
            if (same) {
                for (int position = 0; position < count; position++) {
                    if (produced[position] != entry->whole[position]) { same = false; first_difference = position; break; }
                }
            }
            checked++;
            if (same) equal++;
            emit("tokenizer-check", "\"item\":\"%s\",\"filter\":\"%s\",\"reference_tokens\":%d,"
                                    "\"llama_tokens\":%d,\"first_difference\":%d,\"match\":%s",
                 entry->item, entry->filter, entry->whole_count, count, first_difference,
                 same ? "true" : "false");
        }
        emit("tokenizer-parity", "\"equal\":%d,\"checked\":%d", equal, checked);
    }
    emit("both-resident", NULL);
    llama_model_free(tokenizer);
    emit("vocab-freed", NULL);
    llama_free(ctx);
    llama_model_free(engine);
    emit("end", NULL);
    return 0;
}
