#import "SafariWebExtensionHandler.h"
#import <SafariServices/SafariServices.h>
#import <mach/mach.h>
#import <sys/sysctl.h>
#import <sys/mman.h>
#import <fcntl.h>
#import <unistd.h>

static const size_t StepBytes = 4 * 1024 * 1024;
enum { MaximumSteps = 512 };

static NSDictionary *Identity(void) {
    int mib[] = { CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid() };
    struct kinfo_proc process = {0};
    size_t length = sizeof(process);
    int result = sysctl(mib, 4, &process, &length, NULL, 0);
    if (result != 0 || length == 0) {
        @throw [NSException exceptionWithName:@"ProcessStartTimeUnavailable"
            reason:[NSString stringWithFormat:@"sysctl errno=%d length=%zu", errno, length]
            userInfo:nil];
    }
    return @{@"pid": @(getpid()),
        @"process_start_s": @(process.kp_proc.p_starttime.tv_sec),
        @"process_start_us": @(process.kp_proc.p_starttime.tv_usec)};
}

static uint64_t Footprint(void) {
    task_vm_info_data_t info = {0};
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    kern_return_t result = task_info(mach_task_self(), TASK_VM_INFO,
        (task_info_t)&info, &count);
    if (result != KERN_SUCCESS) {
        @throw [NSException exceptionWithName:@"TaskInfoFailed"
            reason:[NSString stringWithFormat:@"task_info result=%d", result] userInfo:nil];
    }
    return info.phys_footprint;
}

static void Append(NSDictionary *event) {
    NSString *group = [[NSBundle mainBundle] objectForInfoDictionaryKey:@"ProbeGroup"];
    NSURL *container = [[NSFileManager defaultManager]
        containerURLForSecurityApplicationGroupIdentifier:group];
    if (!container) {
        @throw [NSException exceptionWithName:@"AppGroupUnavailable" reason:group userInfo:nil];
    }
    NSURL *url = [container URLByAppendingPathComponent:@"probe.jsonl"];
    NSError *error = nil;
    NSMutableData *line = [[NSJSONSerialization dataWithJSONObject:event options:NSJSONWritingSortedKeys
        error:&error] mutableCopy];
    if (!line) @throw [NSException exceptionWithName:@"JSONFailed" reason:error.description userInfo:nil];
    [line appendBytes:"\n" length:1];
    int fd = open(url.fileSystemRepresentation, O_WRONLY | O_CREAT | O_APPEND, 0600);
    if (fd < 0) @throw [NSException exceptionWithName:@"LogOpenFailed"
        reason:[NSString stringWithFormat:@"errno=%d", errno] userInfo:nil];
    size_t written = 0;
    while (written < line.length) {
        ssize_t count = write(fd, (const char *)line.bytes + written, line.length - written);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) {
            close(fd);
            @throw [NSException exceptionWithName:@"LogWriteFailed" reason:@"write failed" userInfo:nil];
        }
        written += (size_t)count;
    }
    int result = fsync(fd);
    close(fd);
    if (result != 0) @throw [NSException exceptionWithName:@"LogSyncFailed"
        reason:@"fsync failed" userInfo:nil];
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
        Append(start);
        for (size_t step = 1; step <= MaximumSteps; step++) {
            @autoreleasepool {
                void *block = mmap(NULL, StepBytes, PROT_READ | PROT_WRITE,
                    MAP_PRIVATE | MAP_ANON, -1, 0);
                if (block == MAP_FAILED) {
                    @throw [NSException exceptionWithName:@"AllocationFailed"
                        reason:[NSString stringWithFormat:@"mmap errno=%d", errno] userInfo:nil];
                }
                blocks[allocated++] = block;
                // Randomize every byte, touching every page and avoiding compressible zero-fill.
                arc4random_buf(block, StepBytes);
                NSMutableDictionary *event = Event(identity, message, @"ramp-step");
                event[@"step"] = @(step);
                event[@"allocated_bytes"] = @(step * StepBytes);
                event[@"phys_footprint_bytes"] = @(Footprint());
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

@implementation SafariWebExtensionHandler

- (void)beginRequestWithExtensionContext:(NSExtensionContext *)context {
    @try {
        NSExtensionItem *request = context.inputItems.firstObject;
        NSDictionary *message = request.userInfo[SFExtensionMessageKey];
        NSString *command = message[@"command"];
        // Capture idle before identity lookup, JSON serialization or file logging.
        uint64_t idle = [command isEqualToString:@"idle"] ? Footprint() : 0;
        NSDictionary *identity = Identity();
        NSDictionary *reply;
        if ([command isEqualToString:@"ramp"]) {
            reply = Ramp(identity, message);
        } else if ([command isEqualToString:@"idle"] || [command isEqualToString:@"ping"]) {
            NSMutableDictionary *event = Event(identity, message, command);
            if ([command isEqualToString:@"idle"]) event[@"phys_footprint_bytes"] = @(idle);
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
        } @catch (NSException *logError) {
            NSLog(@"Probe error log failed: %@", logError.reason);
        }
        NSExtensionItem *response = [[NSExtensionItem alloc] init];
        response.userInfo = @{SFExtensionMessageKey: @{@"error": exception.name,
            @"detail": exception.reason ?: @""}};
        [context completeRequestReturningItems:@[response] completionHandler:nil];
    }
}

@end
