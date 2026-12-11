// The Safari web extension native handler for section 33's Stage 2.
// Derived from the M-2026-11-10 handler (idle, ping, ramp), with the engine
// command that 33.4 needs: the same archived probe.c measurement, run inside
// the handler process instead of an app process.
#import "handler.h"
#import <SafariServices/SafariServices.h>
#import <mach/mach.h>
#import <sys/sysctl.h>
#import <sys/mman.h>
#import <fcntl.h>
#import <unistd.h>

extern int probe_main(int argc, char **argv);

static const size_t StepBytes = 4 * 1024 * 1024;
enum { MaximumSteps = 512 };

static NSURL *GroupContainer(void) {
    NSString *group = [[NSBundle mainBundle] objectForInfoDictionaryKey:@"ProbeGroup"];
    NSURL *container = [[NSFileManager defaultManager]
        containerURLForSecurityApplicationGroupIdentifier:group];
    if (!container) {
        @throw [NSException exceptionWithName:@"AppGroupUnavailable" reason:group userInfo:nil];
    }
    return container;
}

static NSDictionary *Identity(void) {
    int mib[] = { CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid() };
    struct kinfo_proc process = {0};
    size_t length = sizeof(process);
    if (sysctl(mib, 4, &process, &length, NULL, 0) != 0 || length == 0) {
        @throw [NSException exceptionWithName:@"ProcessStartTimeUnavailable"
            reason:[NSString stringWithFormat:@"sysctl errno=%d", errno] userInfo:nil];
    }
    return @{@"pid": @(getpid()),
             @"process_start_s": @(process.kp_proc.p_starttime.tv_sec),
             @"process_start_us": @(process.kp_proc.p_starttime.tv_usec)};
}

static uint64_t Footprint(void) {
    task_vm_info_data_t info = {0};
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&info, &count) != KERN_SUCCESS) {
        @throw [NSException exceptionWithName:@"TaskInfoFailed" reason:@"task_info" userInfo:nil];
    }
    return info.phys_footprint;
}

static uint64_t FootprintPeak(void) {
    task_vm_info_data_t info = {0};
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&info, &count) != KERN_SUCCESS) return 0;
    return info.ledger_phys_footprint_peak;
}

static uint64_t LimitRemaining(void) {
    task_vm_info_data_t info = {0};
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&info, &count) != KERN_SUCCESS) return 0;
    return info.limit_bytes_remaining;
}

static void Append(NSDictionary *event) {
    NSURL *url = [GroupContainer() URLByAppendingPathComponent:@"probe.jsonl"];
    NSError *error = nil;
    NSMutableData *line = [[NSJSONSerialization dataWithJSONObject:event
        options:NSJSONWritingSortedKeys error:&error] mutableCopy];
    if (!line) @throw [NSException exceptionWithName:@"JSONFailed" reason:error.description userInfo:nil];
    [line appendBytes:"\n" length:1];
    int fd = open(url.fileSystemRepresentation, O_WRONLY | O_CREAT | O_APPEND, 0600);
    if (fd < 0) @throw [NSException exceptionWithName:@"LogOpenFailed"
        reason:[NSString stringWithFormat:@"errno=%d", errno] userInfo:nil];
    size_t written = 0;
    while (written < line.length) {
        ssize_t count = write(fd, (const char *)line.bytes + written, line.length - written);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { close(fd); @throw [NSException exceptionWithName:@"LogWriteFailed"
            reason:@"write" userInfo:nil]; }
        written += (size_t)count;
    }
    fsync(fd);
    close(fd);
}

static NSMutableDictionary *Event(NSDictionary *identity, NSDictionary *message, NSString *kind) {
    NSMutableDictionary *event = [identity mutableCopy];
    event[@"run"] = message[@"run"] ?: @"unspecified";
    event[@"event"] = kind;
    if (message[@"entry_point"]) event[@"entry_point"] = message[@"entry_point"];
    event[@"timestamp_s"] = @([[NSDate date] timeIntervalSince1970]);
    event[@"variant"] = [[NSBundle mainBundle] objectForInfoDictionaryKey:@"ProbeVariant"] ?: @"baseline";
    return event;
}

static NSDictionary *Ramp(NSDictionary *identity, NSDictionary *message) {
    void *blocks[MaximumSteps];
    size_t allocated = 0;
    @try {
        NSMutableDictionary *start = Event(identity, message, @"ramp-start");
        start[@"phys_footprint_bytes"] = @(Footprint());
        start[@"step_bytes"] = @(StepBytes);
        start[@"limit_bytes_remaining"] = @(LimitRemaining());
        Append(start);
        for (size_t step = 1; step <= MaximumSteps; step++) {
            @autoreleasepool {
                void *block = mmap(NULL, StepBytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
                if (block == MAP_FAILED) @throw [NSException exceptionWithName:@"AllocationFailed"
                    reason:[NSString stringWithFormat:@"mmap errno=%d", errno] userInfo:nil];
                blocks[allocated++] = block;
                arc4random_buf(block, StepBytes);
                NSMutableDictionary *event = Event(identity, message, @"ramp-step");
                event[@"step"] = @(step);
                event[@"allocated_bytes"] = @(step * StepBytes);
                event[@"phys_footprint_bytes"] = @(Footprint());
                event[@"limit_bytes_remaining"] = @(LimitRemaining());
                Append(event);
            }
        }
        NSMutableDictionary *complete = Event(identity, message, @"ramp-cap-reached");
        complete[@"allocated_bytes"] = @(MaximumSteps * StepBytes);
        complete[@"phys_footprint_bytes"] = @(Footprint());
        Append(complete);
        return complete;
    } @finally {
        for (size_t index = 0; index < allocated; index++) munmap(blocks[index], StepBytes);
    }
}

// 33.4: the archived harness, in the handler process. Paths are absolute in the
// app group, because the extension's own container is not the app's.
static NSDictionary *Engine(NSDictionary *identity, NSDictionary *message) {
    NSURL *group = GroupContainer();
    NSString *model = [group URLByAppendingPathComponent:
        message[@"model"] ?: @"pico-t-Q8_0.gguf"].path;
    NSString *fixtures = [group URLByAppendingPathComponent:
        message[@"fixtures"] ?: @"f10-s256.tsv"].path;
    NSString *name = message[@"case"] ?: @"handler-case";
    NSString *out = [group URLByAppendingPathComponent:
        [name stringByAppendingString:@".jsonl"]].path;
    NSMutableDictionary *before = Event(identity, message, @"engine-start");
    before[@"phys_footprint_bytes"] = @(Footprint());
    before[@"ledger_phys_footprint_peak"] = @(FootprintPeak());
    before[@"limit_bytes_remaining"] = @(LimitRemaining());
    before[@"model"] = model;
    before[@"fixtures"] = fixtures;
    Append(before);

    NSArray<NSString *> *arguments = @[@"probe", @"--model", model, @"--fixtures", fixtures,
        @"--out", out, @"--case", name, @"--run", message[@"run"] ?: @"handler",
        @"--n-ctx", [(message[@"n_ctx"] ?: @1024) stringValue],
        @"--n-batch", [(message[@"n_batch"] ?: @512) stringValue],
        @"--n-ubatch", [(message[@"n_ubatch"] ?: @64) stringValue],
        @"--n-seq-max", @"2", @"--n-outputs-max", @"2",
        @"--threads", [(message[@"threads"] ?: @4) stringValue],
        @"--reuse", @"seqcp", @"--repeats", [(message[@"repeats"] ?: @1) stringValue], @"--checks"];
    int count = (int)arguments.count;
    char **argv = calloc((size_t)count + 1, sizeof(char *));
    for (int index = 0; index < count; index++) argv[index] = strdup(arguments[index].UTF8String);
    uint64_t started = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
    int status = probe_main(count, argv);
    uint64_t ended = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);

    NSMutableDictionary *after = Event(identity, message, @"engine-complete");
    after[@"status"] = @(status);
    after[@"elapsed_ms"] = @((double)(ended - started) / 1e6);
    after[@"phys_footprint_bytes"] = @(Footprint());
    after[@"ledger_phys_footprint_peak"] = @(FootprintPeak());
    after[@"limit_bytes_remaining"] = @(LimitRemaining());
    after[@"evidence"] = out;
    Append(after);
    return after;
}

@implementation SafariWebExtensionHandler

- (void)beginRequestWithExtensionContext:(NSExtensionContext *)context {
    @try {
        NSExtensionItem *request = context.inputItems.firstObject;
        NSDictionary *message = request.userInfo[SFExtensionMessageKey];
        NSString *command = message[@"command"];
        uint64_t idle = [command isEqualToString:@"idle"] ? Footprint() : 0;
        uint64_t idlePeak = [command isEqualToString:@"idle"] ? FootprintPeak() : 0;
        uint64_t idleLimit = [command isEqualToString:@"idle"] ? LimitRemaining() : 0;
        NSDictionary *identity = Identity();
        NSDictionary *reply;
        if ([command isEqualToString:@"ramp"]) {
            reply = Ramp(identity, message);
        } else if ([command isEqualToString:@"engine"]) {
            reply = Engine(identity, message);
        } else if ([command isEqualToString:@"note"]) {
            // 33.11: the page and the background script record what each
            // behaviour check observed in the same evidence file.
            NSMutableDictionary *event = Event(identity, message, @"note");
            event[@"entry"] = message[@"entry"] ?: @{};
            event[@"phys_footprint_bytes"] = @(Footprint());
            Append(event);
            reply = @{@"noted": @YES};
        } else if ([command isEqualToString:@"idle"] || [command isEqualToString:@"ping"]) {
            NSMutableDictionary *event = Event(identity, message, command);
            if ([command isEqualToString:@"idle"]) {
                event[@"phys_footprint_bytes"] = @(idle);
                event[@"ledger_phys_footprint_peak"] = @(idlePeak);
                event[@"limit_bytes_remaining"] = @(idleLimit);
            } else {
                event[@"phys_footprint_bytes"] = @(Footprint());
                event[@"ledger_phys_footprint_peak"] = @(FootprintPeak());
            }
            if (message[@"gap_s"]) event[@"requested_gap_s"] = message[@"gap_s"];
            if (message[@"page_visible"]) event[@"page_visible"] = message[@"page_visible"];
            if (message[@"hidden_transitions"]) event[@"hidden_transitions"] = message[@"hidden_transitions"];
            Append(event);
            reply = event;
        } else {
            reply = @{@"error": @"Unknown command"};
        }
        NSExtensionItem *response = [[NSExtensionItem alloc] init];
        response.userInfo = @{SFExtensionMessageKey: reply};
        [context completeRequestReturningItems:@[response] completionHandler:nil];
    } @catch (NSException *exception) {
        NSLog(@"Probe request failed: %@: %@", exception.name, exception.reason);
        @try {
            Append(@{@"event": @"probe-error", @"pid": @(getpid()),
                     @"timestamp_s": @([[NSDate date] timeIntervalSince1970]),
                     @"error": exception.name, @"detail": exception.reason ?: @""});
        } @catch (NSException *logError) { NSLog(@"log failed: %@", logError.reason); }
        NSExtensionItem *response = [[NSExtensionItem alloc] init];
        response.userInfo = @{SFExtensionMessageKey: @{@"error": exception.name,
                                                       @"detail": exception.reason ?: @""}};
        [context completeRequestReturningItems:@[response] completionHandler:nil];
    }
}

@end
