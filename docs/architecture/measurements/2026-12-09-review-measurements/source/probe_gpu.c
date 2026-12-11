// Decision-runtime spike harness for unpolar: basal prompt format 2 on llama.cpp.
//
// One process runs one configuration and prints JSONL events carrying the
// kernel footprint at every step. It is a feasibility harness, not the product
// `BasalRuntime`: prompts and reference token ids are rendered by the basal
// engine's own code (tools/make_fixtures.py) and read here from a fixture file,
// so this file never reimplements the format-2 templates.
//
// Measures, per configuration:
//   - footprint by step: vocabulary, weights, context, first decode
//   - the format-2 readout from the option-code logits, with calibration
//   - per-item latency against the number of active filters
//   - whether one decoded state can serve every question of an item, by
//     sequence copy, saved sequence state, or rollback truncation
//
// Build and usage: see ../README.md

#include "llama.h"
#include "ggml-backend.h"

#include <mach/mach.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <math.h>
#include <unistd.h>
#include <TargetConditionals.h>

#if TARGET_OS_IPHONE
#include <os/proc.h>
#endif

#define MAX_FIXTURES 64
#define MAX_CODES 32

// ---------------------------------------------------------------- environment

static FILE *g_out = NULL;
static const char *g_run = "run";
static const char *g_case = "case";

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1.0e6;
}

typedef struct {
    uint64_t footprint;
    uint64_t peak;
    uint64_t available;
    uint64_t resident;
} memory_reading;

static memory_reading read_memory(void) {
    memory_reading reading = {0};
    task_vm_info_data_t info;
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&info, &count) == KERN_SUCCESS) {
        reading.footprint = info.phys_footprint;
        reading.resident = info.resident_size;
        if (count >= TASK_VM_INFO_REV4_COUNT) {
            reading.peak = info.ledger_phys_footprint_peak;
        }
        reading.available = info.limit_bytes_remaining;
    }
#if TARGET_OS_IPHONE
    reading.available = os_proc_available_memory();
#endif
    return reading;
}

static void emit(const char *event, const char *extra_format, ...) {
    memory_reading memory = read_memory();
    fprintf(g_out, "{\"event\":\"%s\",\"run\":\"%s\",\"case\":\"%s\"", event, g_run, g_case);
    fprintf(g_out, ",\"phys_footprint\":%llu,\"ledger_phys_footprint_peak\":%llu",
            (unsigned long long)memory.footprint, (unsigned long long)memory.peak);
    fprintf(g_out, ",\"resident_size\":%llu,\"limit_bytes_remaining\":%llu",
            (unsigned long long)memory.resident, (unsigned long long)memory.available);
    fprintf(g_out, ",\"monotonic_ms\":%.3f,\"pid\":%d", now_ms(), (int)getpid());
    if (extra_format != NULL) {
        fputc(',', g_out);
        va_list arguments;
        va_start(arguments, extra_format);
        vfprintf(g_out, extra_format, arguments);
        va_end(arguments);
    }
    fputs("}\n", g_out);
    fflush(g_out);
}

// On a device the process runs inside its container, so a relative path is
// resolved against it: the harness is given "Documents/..." paths there.
static const char *resolve_path(const char *path) {
    static char buffer[1024];
    if (path == NULL || path[0] == '/') {
        return path;
    }
    const char *home = getenv("HOME");
    if (home == NULL) {
        return path;
    }
    snprintf(buffer, sizeof(buffer), "%s/%s", home, path);
    return buffer;
}

static void escape_into(char *destination, size_t limit, const char *source) {
    size_t written = 0;
    for (const char *cursor = source; *cursor != '\0' && written + 8 < limit; cursor++) {
        unsigned char character = (unsigned char)*cursor;
        if (character == '"' || character == '\\') {
            destination[written++] = '\\';
            destination[written++] = (char)character;
        } else if (character == '\n') {
            destination[written++] = '\\';
            destination[written++] = 'n';
        } else if (character < 0x20) {
            written += (size_t)snprintf(destination + written, limit - written, "\\u%04x", character);
        } else {
            destination[written++] = (char)character;
        }
    }
    destination[written] = '\0';
}

// llama.cpp reports its own buffer sizes through this callback. The memory
// ledger of section 29.4 cites those numbers, so every line is kept.
static void log_callback(enum ggml_log_level level, const char *text, void *user_data) {
    (void)user_data;
    if (text == NULL) {
        return;
    }
    char buffer[4096];
    escape_into(buffer, sizeof(buffer), text);
    size_t length = strlen(buffer);
    while (length > 0 && (buffer[length - 1] == '\n' || buffer[length - 1] == ' ')) {
        buffer[--length] = '\0';
    }
    if (length == 0) {
        return;
    }
    emit("llama-log", "\"level\":%d,\"text\":\"%s\"", (int)level, buffer);
}

// ------------------------------------------------------------------- fixtures

typedef struct {
    char item[32];
    char filter[48];
    char type[16];
    char lang[8];
    int state_tokens;
    double temperature;
    int code_count;
    llama_token code_ids[MAX_CODES];
    llama_token *head_ids;
    int head_count;
    llama_token *tail_ids;
    int tail_count;
    llama_token *whole_ids;
    int whole_count;
    char *prompt;
} fixture;

static fixture g_fixtures[MAX_FIXTURES];
static int g_fixture_count = 0;

static llama_token *parse_ids(const char *text, int *count_out) {
    int capacity = 16, count = 0;
    llama_token *values = (llama_token *)malloc((size_t)capacity * sizeof(llama_token));
    const char *cursor = text;
    while (*cursor != '\0') {
        char *end = NULL;
        long value = strtol(cursor, &end, 10);
        if (end == cursor) {
            break;
        }
        if (count == capacity) {
            capacity *= 2;
            values = (llama_token *)realloc(values, (size_t)capacity * sizeof(llama_token));
        }
        values[count++] = (llama_token)value;
        cursor = (*end == ',') ? end + 1 : end;
    }
    *count_out = count;
    return values;
}

static char *unescape(const char *source) {
    size_t length = strlen(source);
    char *result = (char *)malloc(length + 1);
    size_t written = 0;
    for (size_t index = 0; index < length; index++) {
        if (source[index] == '\\' && index + 1 < length) {
            char next = source[++index];
            if (next == 'n') { result[written++] = '\n'; }
            else if (next == 't') { result[written++] = '\t'; }
            else if (next == 'r') { result[written++] = '\r'; }
            else { result[written++] = next; }
        } else {
            result[written++] = source[index];
        }
    }
    result[written] = '\0';
    return result;
}

// Columns: item, filter, type, lang, state_tokens, temperature, n_codes,
//          code_ids, head_ids, tail_ids, whole_ids, prompt
static bool load_fixtures(const char *path) {
    FILE *file = fopen(path, "r");
    if (file == NULL) {
        return false;
    }
    char *line = NULL;
    size_t capacity = 0;
    ssize_t length = 0;
    while ((length = getline(&line, &capacity, file)) > 0 && g_fixture_count < MAX_FIXTURES) {
        if (line[0] == '#' || line[0] == '\n') {
            continue;
        }
        if (line[length - 1] == '\n') {
            line[length - 1] = '\0';
        }
        char *fields[12] = {0};
        int field_count = 0;
        char *cursor = line;
        while (field_count < 12) {
            fields[field_count++] = cursor;
            char *tab = strchr(cursor, '\t');
            if (tab == NULL) {
                break;
            }
            *tab = '\0';
            cursor = tab + 1;
        }
        if (field_count < 12) {
            continue;
        }
        fixture *entry = &g_fixtures[g_fixture_count++];
        snprintf(entry->item, sizeof(entry->item), "%s", fields[0]);
        snprintf(entry->filter, sizeof(entry->filter), "%s", fields[1]);
        snprintf(entry->type, sizeof(entry->type), "%s", fields[2]);
        snprintf(entry->lang, sizeof(entry->lang), "%s", fields[3]);
        entry->state_tokens = atoi(fields[4]);
        entry->temperature = atof(fields[5]);
        entry->code_count = atoi(fields[6]);
        int parsed = 0;
        llama_token *codes = parse_ids(fields[7], &parsed);
        if (parsed > MAX_CODES) {
            parsed = MAX_CODES;
        }
        for (int index = 0; index < parsed; index++) {
            entry->code_ids[index] = codes[index];
        }
        entry->code_count = parsed;
        free(codes);
        entry->head_ids = parse_ids(fields[8], &entry->head_count);
        entry->tail_ids = parse_ids(fields[9], &entry->tail_count);
        entry->whole_ids = parse_ids(fields[10], &entry->whole_count);
        entry->prompt = unescape(fields[11]);
    }
    free(line);
    fclose(file);
    return g_fixture_count > 0;
}

// --------------------------------------------------------------------- readout

// p_cal = softmax(log(max(p, 1e-12)) / T) over the option codes (FORMAT2 step 5).
static void read_probabilities(const float *logits, const llama_token *codes, int code_count,
                               double temperature, double *probabilities, bool *finite) {
    double maximum = -INFINITY;
    *finite = true;
    for (int index = 0; index < code_count; index++) {
        double value = (double)logits[codes[index]];
        if (!isfinite(value)) {
            *finite = false;
        }
        if (value > maximum) {
            maximum = value;
        }
    }
    double sum = 0.0;
    for (int index = 0; index < code_count; index++) {
        probabilities[index] = exp((double)logits[codes[index]] - maximum);
        sum += probabilities[index];
    }
    for (int index = 0; index < code_count; index++) {
        probabilities[index] /= (sum > 0.0 ? sum : 1.0);
    }
    if (temperature > 0.0 && fabs(temperature - 1.0) > 1e-9) {
        double calibrated = 0.0;
        for (int index = 0; index < code_count; index++) {
            double floored = probabilities[index] > 1e-12 ? probabilities[index] : 1e-12;
            probabilities[index] = exp(log(floored) / temperature);
            calibrated += probabilities[index];
        }
        for (int index = 0; index < code_count; index++) {
            probabilities[index] /= (calibrated > 0.0 ? calibrated : 1.0);
        }
    }
}

static void print_probabilities(const fixture *entry, const char *mode, int repeat,
                               const double *probabilities) {
    fprintf(g_out, "{\"event\":\"probabilities\",\"run\":\"%s\",\"case\":\"%s\",\"item\":\"%s\","
                   "\"filter\":\"%s\",\"mode\":\"%s\",\"repeat\":%d,\"p\":[",
            g_run, g_case, entry->item, entry->filter, mode, repeat);
    for (int index = 0; index < entry->code_count; index++) {
        fprintf(g_out, "%s%.9f", index == 0 ? "" : ",", probabilities[index]);
    }
    fputs("]}\n", g_out);
    fflush(g_out);
}

// ----------------------------------------------------------------- decoding

typedef struct {
    struct llama_context *ctx;
    struct llama_batch batch;
    int n_batch;
} runner;

static int decode_tokens(runner *state, const llama_token *tokens, int count,
                         llama_seq_id seq, int start_position) {
    int offset = 0;
    while (offset < count) {
        int chunk = count - offset;
        if (chunk > state->n_batch) {
            chunk = state->n_batch;
        }
        state->batch.n_tokens = chunk;
        for (int index = 0; index < chunk; index++) {
            state->batch.token[index] = tokens[offset + index];
            state->batch.pos[index] = start_position + offset + index;
            state->batch.n_seq_id[index] = 1;
            state->batch.seq_id[index][0] = seq;
            state->batch.logits[index] = (offset + index == count - 1) ? 1 : 0;
        }
        int status = llama_decode(state->ctx, state->batch);
        if (status != 0) {
            return status;
        }
        offset += chunk;
    }
    return 0;
}

// TOK-01: llama.cpp's tokenizer must give the token ids the basal engine's
// Hugging Face tokenizer gave for the same prompt.
static void check_tokenizer(const struct llama_vocab *vocab, const fixture *entry) {
    int limit = entry->whole_count + 64;
    llama_token *ours = (llama_token *)malloc((size_t)limit * sizeof(llama_token));
    int count = llama_tokenize(vocab, entry->prompt, (int)strlen(entry->prompt), ours, limit, false, true);
    int first_difference = -1;
    if (count == entry->whole_count) {
        for (int index = 0; index < count; index++) {
            if (ours[index] != entry->whole_ids[index]) {
                first_difference = index;
                break;
            }
        }
    }
    emit("tokenizer-check", "\"item\":\"%s\",\"filter\":\"%s\",\"reference_tokens\":%d,"
                            "\"llama_tokens\":%d,\"first_difference\":%d,\"match\":%s",
         entry->item, entry->filter, entry->whole_count, count, first_difference,
         (count == entry->whole_count && first_difference < 0) ? "true" : "false");
    free(ours);
}

// Every option code must be a single token at the answer position (DEC-02).
static void check_codes(const struct llama_vocab *vocab, const fixture *entry) {
    size_t prompt_length = strlen(entry->prompt);
    int base_limit = entry->whole_count + 64;
    llama_token *base = (llama_token *)malloc((size_t)base_limit * sizeof(llama_token));
    int base_count = llama_tokenize(vocab, entry->prompt, (int)prompt_length, base, base_limit, false, true);
    int agree = 0, single = 0;
    char *buffer = (char *)malloc(prompt_length + 16);
    memcpy(buffer, entry->prompt, prompt_length);
    for (int index = 0; index < entry->code_count; index++) {
        char piece[16];
        int piece_length = llama_token_to_piece(vocab, entry->code_ids[index], piece, sizeof(piece) - 1, 0, false);
        if (piece_length <= 0) {
            continue;
        }
        piece[piece_length] = '\0';
        memcpy(buffer + prompt_length, piece, (size_t)piece_length + 1);
        llama_token *extended = (llama_token *)malloc((size_t)(base_limit + 8) * sizeof(llama_token));
        int extended_count = llama_tokenize(vocab, buffer, (int)(prompt_length + (size_t)piece_length),
                                            extended, base_limit + 8, false, true);
        if (extended_count == base_count + 1) {
            single++;
            if (extended[extended_count - 1] == entry->code_ids[index]) {
                agree++;
            }
        }
        free(extended);
    }
    emit("code-check", "\"item\":\"%s\",\"filter\":\"%s\",\"codes\":%d,\"single_token\":%d,"
                       "\"agree_with_reference\":%d",
         entry->item, entry->filter, entry->code_count, single, agree);
    free(buffer);
    free(base);
}

// ---------------------------------------------------------------------- main

static void usage(void) {
    fprintf(stderr,
            "probe --model PATH [--fixtures PATH] [--case NAME] [--run NAME]\n"
            "      [--n-ctx N] [--n-batch N] [--n-ubatch N] [--n-seq-max N]\n"
            "      [--n-outputs-max N] [--n-outputs-max-per-seq N] [--n-rs-seq N]\n"
            "      [--threads N] [--load-mode auto|none|mmap|mlock|mmap_mlock|direct]\n"
            "      [--lazy off|auto|on] [--extra-bufts] [--no-alloc] [--vocab-only]\n"
            "      [--kv-unified 0|1] [--reuse scratch|seqcp|state|trunc] [--repeats N]\n"
            "      [--checks] [--out PATH]\n");
}

static enum llama_load_mode parse_load_mode(const char *name) {
    if (strcmp(name, "none") == 0) { return LLAMA_LOAD_MODE_NONE; }
    if (strcmp(name, "mmap") == 0) { return LLAMA_LOAD_MODE_MMAP; }
    if (strcmp(name, "mlock") == 0) { return LLAMA_LOAD_MODE_MLOCK; }
    if (strcmp(name, "mmap_mlock") == 0) { return LLAMA_LOAD_MODE_MMAP_MLOCK; }
    if (strcmp(name, "direct") == 0) { return LLAMA_LOAD_MODE_DIRECT_IO; }
    return LLAMA_LOAD_MODE_AUTO;
}

int main(int argc, char **argv) {
    g_out = stdout;
    const char *model_path = NULL;
    const char *fixtures_path = NULL;
    const char *output_path = NULL;
    const char *reuse_mode = "scratch";
    const char *load_mode_name = "mmap";
    const char *lazy_name = "off";
    int n_ctx = 2048, n_batch = 512, n_ubatch = 512, n_seq_max = 2;
    int n_outputs_max = 0, n_outputs_max_per_seq = 0, n_rs_seq = 0;
    int threads = 4, repeats = 1, kv_unified = 1, n_gpu_layers = 0;
    bool vocab_only = false, no_alloc = false, extra_bufts = false, checks = false;
    bool cpu_only = false, backend_load = true;

    for (int index = 1; index < argc; index++) {
        const char *flag = argv[index];
        const char *value = (index + 1 < argc) ? argv[index + 1] : NULL;
        if (strcmp(flag, "--model") == 0 && value) { model_path = argv[++index]; }
        else if (strcmp(flag, "--fixtures") == 0 && value) { fixtures_path = argv[++index]; }
        else if (strcmp(flag, "--out") == 0 && value) { output_path = argv[++index]; }
        else if (strcmp(flag, "--case") == 0 && value) { g_case = argv[++index]; }
        else if (strcmp(flag, "--run") == 0 && value) { g_run = argv[++index]; }
        else if (strcmp(flag, "--reuse") == 0 && value) { reuse_mode = argv[++index]; }
        else if (strcmp(flag, "--load-mode") == 0 && value) { load_mode_name = argv[++index]; }
        else if (strcmp(flag, "--lazy") == 0 && value) { lazy_name = argv[++index]; }
        else if (strcmp(flag, "--n-ctx") == 0 && value) { n_ctx = atoi(argv[++index]); }
        else if (strcmp(flag, "--n-batch") == 0 && value) { n_batch = atoi(argv[++index]); }
        else if (strcmp(flag, "--n-ubatch") == 0 && value) { n_ubatch = atoi(argv[++index]); }
        else if (strcmp(flag, "--n-seq-max") == 0 && value) { n_seq_max = atoi(argv[++index]); }
        else if (strcmp(flag, "--n-outputs-max") == 0 && value) { n_outputs_max = atoi(argv[++index]); }
        else if (strcmp(flag, "--n-outputs-max-per-seq") == 0 && value) { n_outputs_max_per_seq = atoi(argv[++index]); }
        else if (strcmp(flag, "--n-rs-seq") == 0 && value) { n_rs_seq = atoi(argv[++index]); }
        else if (strcmp(flag, "--threads") == 0 && value) { threads = atoi(argv[++index]); }
        else if (strcmp(flag, "--n-gpu-layers") == 0 && value) { n_gpu_layers = atoi(argv[++index]); }
        else if (strcmp(flag, "--repeats") == 0 && value) { repeats = atoi(argv[++index]); }
        else if (strcmp(flag, "--kv-unified") == 0 && value) { kv_unified = atoi(argv[++index]); }
        else if (strcmp(flag, "--vocab-only") == 0) { vocab_only = true; }
        else if (strcmp(flag, "--no-alloc") == 0) { no_alloc = true; }
        else if (strcmp(flag, "--extra-bufts") == 0) { extra_bufts = true; }
        else if (strcmp(flag, "--checks") == 0) { checks = true; }
        else if (strcmp(flag, "--cpu-only") == 0) { cpu_only = true; }
        else if (strcmp(flag, "--no-backend-load") == 0) { backend_load = false; }
        else { usage(); return 2; }
    }
    if (model_path == NULL) {
        usage();
        return 2;
    }
    model_path = strdup(resolve_path(model_path));
    if (fixtures_path != NULL) {
        fixtures_path = strdup(resolve_path(fixtures_path));
    }
    if (output_path != NULL) {
        output_path = strdup(resolve_path(output_path));
        g_out = fopen(output_path, "a");
        if (g_out == NULL) {
            fprintf(stderr, "cannot open %s\n", output_path);
            return 2;
        }
    }

    llama_log_set(log_callback, NULL);
    emit("start", "\"model\":\"%s\",\"n_ctx\":%d,\"n_batch\":%d,\"n_ubatch\":%d,\"n_seq_max\":%d,"
                  "\"n_outputs_max\":%d,\"n_outputs_max_per_seq\":%d,\"n_rs_seq\":%d,\"threads\":%d,"
                  "\"load_mode\":\"%s\",\"lazy\":\"%s\",\"extra_bufts\":%s,\"no_alloc\":%s,"
                  "\"vocab_only\":%s,\"kv_unified\":%d,\"reuse\":\"%s\",\"repeats\":%d,\"n_gpu_layers\":%d",
         model_path, n_ctx, n_batch, n_ubatch, n_seq_max, n_outputs_max, n_outputs_max_per_seq,
         n_rs_seq, threads, load_mode_name, lazy_name, extra_bufts ? "true" : "false",
         no_alloc ? "true" : "false", vocab_only ? "true" : "false", kv_unified, reuse_mode, repeats, n_gpu_layers);

    if (backend_load) {
        ggml_backend_load_all();
    }
    // Enumerating devices itself initializes every registered backend, so it
    // is not done here: that would charge Metal's cost before the model loads.
    emit("backend-ready", NULL);

    // The handler runs on the CPU on both platforms (PERF-08). Passing only the
    // CPU device keeps llama.cpp from preparing a GPU device at all, which
    // otherwise compiles its shader libraries into this process.
    static ggml_backend_dev_t chosen[2] = {NULL, NULL};
    struct llama_model_params model_params = llama_model_default_params();
    if (cpu_only) {
        for (size_t index = 0; index < ggml_backend_dev_count(); index++) {
            ggml_backend_dev_t device = ggml_backend_dev_get(index);
            if (ggml_backend_dev_type(device) == GGML_BACKEND_DEVICE_TYPE_CPU) {
                chosen[0] = device;
                break;
            }
        }
        if (chosen[0] == NULL) {
            emit("cpu-device-missing", NULL);
            return 1;
        }
        model_params.devices = chosen;
        emit("cpu-only-device", "\"name\":\"%s\"", ggml_backend_dev_name(chosen[0]));
    }
    model_params.n_gpu_layers = n_gpu_layers;
    model_params.load_mode = parse_load_mode(load_mode_name);
    model_params.lazy_mode = strcmp(lazy_name, "on") == 0 ? LLAMA_LAZY_MODE_ON
                           : strcmp(lazy_name, "auto") == 0 ? LLAMA_LAZY_MODE_AUTO
                           : LLAMA_LAZY_MODE_OFF;
    model_params.use_extra_bufts = extra_bufts;
    model_params.vocab_only = vocab_only;
    model_params.no_alloc = no_alloc;

    double started = now_ms();
    struct llama_model *model = llama_model_load_from_file(model_path, model_params);
    double load_ms = now_ms() - started;
    if (model == NULL) {
        emit("model-load-failed", "\"load_ms\":%.3f", load_ms);
        return 1;
    }
    const struct llama_vocab *vocab = llama_model_get_vocab(model);
    emit("model-loaded", "\"load_ms\":%.3f,\"n_vocab\":%d,\"n_params\":%llu,\"model_size\":%llu",
         load_ms, llama_vocab_n_tokens(vocab),
         (unsigned long long)llama_model_n_params(model),
         (unsigned long long)llama_model_size(model));

    bool have_fixtures = fixtures_path != NULL && load_fixtures(fixtures_path);
    if (have_fixtures) {
        emit("fixtures-loaded", "\"count\":%d", g_fixture_count);
    }

    if (vocab_only || no_alloc) {
        // Touch the tokenizer so its own tables are built, then stop: this is
        // the vocabulary's share of the footprint, with no weights or context.
        if (have_fixtures) {
            for (int index = 0; index < g_fixture_count; index++) {
                check_tokenizer(vocab, &g_fixtures[index]);
            }
        } else {
            llama_token tokens[256];
            int count = llama_tokenize(vocab, "Czy ten wpis jest obraźliwy?", 29, tokens, 256, false, true);
            emit("tokenized-only", "\"n_tokens\":%d", count);
        }
        emit("end", NULL);
        llama_model_free(model);
        return 0;
    }

    struct llama_context_params context_params = llama_context_default_params();
    context_params.n_ctx = (uint32_t)n_ctx;
    context_params.n_batch = (uint32_t)n_batch;
    context_params.n_ubatch = (uint32_t)n_ubatch;
    context_params.n_seq_max = (uint32_t)n_seq_max;
    context_params.n_outputs_max = (uint32_t)n_outputs_max;
    context_params.n_outputs_max_per_seq = (uint32_t)n_outputs_max_per_seq;
    context_params.n_rs_seq = (uint32_t)n_rs_seq;
    context_params.n_threads = threads;
    context_params.n_threads_batch = threads;
    context_params.kv_unified = kv_unified != 0;
    context_params.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_DISABLED;

    started = now_ms();
    struct llama_context *ctx = llama_init_from_model(model, context_params);
    double context_ms = now_ms() - started;
    if (ctx == NULL) {
        emit("context-failed", "\"context_ms\":%.3f", context_ms);
        llama_model_free(model);
        return 1;
    }
    emit("context-created", "\"context_ms\":%.3f,\"n_ctx_actual\":%u,\"n_seq_max_actual\":%u",
         context_ms, llama_n_ctx(ctx), llama_n_seq_max(ctx));

    if (!have_fixtures) {
        emit("no-fixtures", NULL);
        emit("end", NULL);
        llama_free(ctx);
        llama_model_free(model);
        return 0;
    }

    if (checks) {
        for (int index = 0; index < g_fixture_count; index++) {
            check_tokenizer(vocab, &g_fixtures[index]);
            check_codes(vocab, &g_fixtures[index]);
        }
    }

    runner state = {.ctx = ctx, .n_batch = n_batch};
    state.batch = llama_batch_init(n_batch, 0, n_seq_max);
    llama_memory_t memory = llama_get_memory(ctx);

    double probabilities[MAX_CODES];
    uint8_t *saved_state = NULL;
    size_t saved_size = 0;
    bool reuse = strcmp(reuse_mode, "scratch") != 0;

    for (int repeat = 0; repeat < repeats; repeat++) {
        bool prefix_decoded = false;
        int prefix_tokens = 0;
        double item_started = now_ms();

        for (int index = 0; index < g_fixture_count; index++) {
            fixture *entry = &g_fixtures[index];

            if (!reuse) {
                // seq_rm with a negative sequence id is documented as "match
                // any sequence" but b12110 refuses it against n_seq_max, so
                // the whole memory is cleared instead.
                llama_memory_clear(memory, true);
                double prefill_started = now_ms();
                int status = decode_tokens(&state, entry->whole_ids, entry->whole_count, 0, 0);
                double prefill_ms = now_ms() - prefill_started;
                if (status != 0) {
                    emit("decode-failed", "\"item\":\"%s\",\"filter\":\"%s\",\"status\":%d,\"n_tokens\":%d",
                         entry->item, entry->filter, status, entry->whole_count);
                    continue;
                }
                const float *logits = llama_get_logits_ith(ctx, -1);
                bool finite = false;
                read_probabilities(logits, entry->code_ids, entry->code_count, entry->temperature,
                                   probabilities, &finite);
                emit("decoded", "\"item\":\"%s\",\"filter\":\"%s\",\"repeat\":%d,\"mode\":\"scratch\","
                                "\"type\":\"%s\",\"n_tokens\":%d,\"prefill_ms\":%.3f,\"finite\":%s,"
                                "\"state_tokens\":%d",
                     entry->item, entry->filter, repeat, entry->type, entry->whole_count,
                     prefill_ms, finite ? "true" : "false", entry->state_tokens);
                print_probabilities(entry, "scratch", repeat, probabilities);
                continue;
            }

            if (!prefix_decoded) {
                llama_memory_clear(memory, true);
                double prefix_started = now_ms();
                int status = decode_tokens(&state, entry->head_ids, entry->head_count, 0, 0);
                double prefix_ms = now_ms() - prefix_started;
                if (status != 0) {
                    emit("prefix-decode-failed", "\"status\":%d,\"n_tokens\":%d", status, entry->head_count);
                    break;
                }
                prefix_tokens = entry->head_count;
                prefix_decoded = true;
                emit("prefix-decoded", "\"item\":\"%s\",\"repeat\":%d,\"n_tokens\":%d,\"prefix_ms\":%.3f",
                     entry->item, repeat, entry->head_count, prefix_ms);
                if (strcmp(reuse_mode, "state") == 0 && saved_state == NULL) {
                    saved_size = llama_state_seq_get_size(ctx, 0);
                    saved_state = (uint8_t *)malloc(saved_size);
                    size_t written = llama_state_seq_get_data(ctx, saved_state, saved_size, 0);
                    emit("state-saved", "\"size\":%llu,\"written\":%llu",
                         (unsigned long long)saved_size, (unsigned long long)written);
                    if (written == 0) {
                        emit("state-save-failed", NULL);
                        break;
                    }
                }
            }

            llama_seq_id target = 0;
            double question_started = now_ms();
            if (strcmp(reuse_mode, "seqcp") == 0) {
                target = 1;
                llama_memory_seq_rm(memory, 1, -1, -1);
                llama_memory_seq_cp(memory, 0, 1, -1, -1);
            } else if (strcmp(reuse_mode, "state") == 0) {
                size_t read = llama_state_seq_set_data(ctx, saved_state, saved_size, 0);
                if (read == 0) {
                    emit("state-restore-failed", "\"item\":\"%s\",\"filter\":\"%s\"",
                         entry->item, entry->filter);
                    break;
                }
            }
            int status = decode_tokens(&state, entry->tail_ids, entry->tail_count, target, prefix_tokens);
            double question_ms = now_ms() - question_started;
            if (status != 0) {
                emit("question-decode-failed", "\"item\":\"%s\",\"filter\":\"%s\",\"status\":%d,"
                                               "\"mode\":\"%s\",\"n_tokens\":%d",
                     entry->item, entry->filter, status, reuse_mode, entry->tail_count);
                break;
            }
            const float *logits = llama_get_logits_ith(ctx, -1);
            bool finite = false;
            read_probabilities(logits, entry->code_ids, entry->code_count, entry->temperature,
                               probabilities, &finite);
            emit("decoded", "\"item\":\"%s\",\"filter\":\"%s\",\"repeat\":%d,\"mode\":\"%s\","
                            "\"type\":\"%s\",\"n_tokens\":%d,\"prefix_tokens\":%d,"
                            "\"question_tokens\":%d,\"question_ms\":%.3f,\"finite\":%s,"
                            "\"state_tokens\":%d",
                 entry->item, entry->filter, repeat, reuse_mode, entry->type,
                 entry->head_count + entry->tail_count, prefix_tokens, entry->tail_count,
                 question_ms, finite ? "true" : "false", entry->state_tokens);
            print_probabilities(entry, reuse_mode, repeat, probabilities);

            if (strcmp(reuse_mode, "seqcp") == 0) {
                llama_memory_seq_rm(memory, 1, -1, -1);
            } else if (strcmp(reuse_mode, "trunc") == 0) {
                // Roll the sequence back to the end of the state. Recurrent
                // memory refuses a partial removal unless rollback snapshots
                // are configured (n_rs_seq).
                bool removed = llama_memory_seq_rm(memory, 0, prefix_tokens, -1);
                emit("truncated", "\"item\":\"%s\",\"filter\":\"%s\",\"removed\":%s,\"pos_max\":%d",
                     entry->item, entry->filter, removed ? "true" : "false",
                     (int)llama_memory_seq_pos_max(memory, 0));
                if (!removed) {
                    break;
                }
            }
        }
        emit("item-complete", "\"repeat\":%d,\"mode\":\"%s\",\"item_ms\":%.3f,\"filters\":%d",
             repeat, reuse_mode, now_ms() - item_started, g_fixture_count);
    }

    emit("end", NULL);
    if (saved_state != NULL) {
        free(saved_state);
    }
    llama_batch_free(state.batch);
    llama_free(ctx);
    llama_model_free(model);
    return 0;
}
