// Experiment 33.18: NSDataDetector redaction speed and what it finds in Polish.
// One detector with .link, .phoneNumber and .address, created once per process
// and reused, writing [URL], [EMAIL], [PHONE] and [ADDRESS] in one pass, then a
// second scan that fails closed (docs/31-privacy-consent-and-legal-notices.md 31.2).
#import <Foundation/Foundation.h>
#import <mach/mach.h>

static uint64_t Footprint(void) {
    task_vm_info_data_t info = {0};
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&info, &count) != KERN_SUCCESS) return 0;
    return info.phys_footprint;
}

static NSString *PlaceholderFor(NSTextCheckingResult *match) {
    if (match.resultType == NSTextCheckingTypeLink) {
        return [match.URL.scheme isEqualToString:@"mailto"] ? @"[EMAIL]" : @"[URL]";
    }
    if (match.resultType == NSTextCheckingTypePhoneNumber) return @"[PHONE]";
    if (match.resultType == NSTextCheckingTypeAddress) return @"[ADDRESS]";
    return @"[REDACTED]";
}

static NSString *RedactOnce(NSDataDetector *detector, NSString *text, NSMutableDictionary *classCounts) {
    NSArray<NSTextCheckingResult *> *matches =
        [detector matchesInString:text options:0 range:NSMakeRange(0, text.length)];
    NSMutableString *result = [NSMutableString stringWithCapacity:text.length];
    NSUInteger cursor = 0;
    for (NSTextCheckingResult *match in matches) {
        if (match.range.location < cursor) continue;  // overlapping match
        [result appendString:[text substringWithRange:NSMakeRange(cursor, match.range.location - cursor)]];
        NSString *placeholder = PlaceholderFor(match);
        [result appendString:placeholder];
        if (classCounts) classCounts[placeholder] = @([classCounts[placeholder] intValue] + 1);
        cursor = match.range.location + match.range.length;
    }
    [result appendString:[text substringFromIndex:cursor]];
    return result;
}

NSDictionary *RedactionMeasure(NSString *fixturesPath, int repeats) {
    NSData *data = [NSData dataWithContentsOfFile:fixturesPath];
    if (!data) return @{@"error": [@"fixtures unreadable: " stringByAppendingString:fixturesPath]};
    NSError *error = nil;
    NSDictionary *fixtures = [NSJSONSerialization JSONObjectWithData:data options:0 error:&error];
    if (!fixtures) return @{@"error": error.description};

    uint64_t beforeDetector = Footprint();
    // One detector per process, reused for every item (31.2 item 2).
    NSDataDetector *detector = [NSDataDetector dataDetectorWithTypes:
        (NSTextCheckingTypeLink | NSTextCheckingTypePhoneNumber | NSTextCheckingTypeAddress) error:&error];
    if (!detector) return @{@"error": error.description};
    uint64_t afterDetector = Footprint();

    NSMutableArray *itemRows = [NSMutableArray array];
    NSMutableArray *allTimes = [NSMutableArray array];
    uint64_t peak = afterDetector;
    for (NSDictionary *item in fixtures[@"items"]) {
        NSString *text = item[@"text"];
        NSMutableArray *times = [NSMutableArray arrayWithCapacity:(NSUInteger)repeats];
        NSMutableArray *firstPassTimes = [NSMutableArray arrayWithCapacity:(NSUInteger)repeats];
        NSMutableDictionary *counts = nil;
        NSString *redacted = nil;
        BOOL secondPassClean = NO;
        double firstCallMs = 0;
        for (int repeat = 0; repeat < repeats; repeat++) {
            NSMutableDictionary *thisRun = [NSMutableDictionary dictionary];
            uint64_t started = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
            NSString *out = RedactOnce(detector, text, thisRun);
            uint64_t redacted_at = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
            // Step 4, fail closed: the detector scans the result again.
            NSArray *again = [detector matchesInString:out options:0 range:NSMakeRange(0, out.length)];
            uint64_t ended = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
            [times addObject:@((double)(ended - started) / 1e6)];
            [firstPassTimes addObject:@((double)(redacted_at - started) / 1e6)];
            if (repeat == 0) {
                counts = thisRun; redacted = out; secondPassClean = (again.count == 0);
                firstCallMs = (double)(ended - started) / 1e6;
            }
            uint64_t now = Footprint();
            if (now > peak) peak = now;
        }
        NSArray *sortedFirstPass = [firstPassTimes sortedArrayUsingSelector:@selector(compare:)];
        [allTimes addObjectsFromArray:times];
        NSArray *sorted = [times sortedArrayUsingSelector:@selector(compare:)];
        NSMutableDictionary *recall = [NSMutableDictionary dictionary];
        for (NSDictionary *planted in item[@"planted"]) {
            NSString *klass = planted[@"class"];
            NSString *value = planted[@"text"];
            BOOL gone = ([redacted rangeOfString:value].location == NSNotFound);
            NSMutableArray *rows = recall[klass] ?: [NSMutableArray array];
            [rows addObject:@{@"text": value, @"removed": @(gone)}];
            recall[klass] = rows;
        }
        [itemRows addObject:@{
            @"id": item[@"id"], @"lang": item[@"lang"], @"chars": @(text.length),
            @"bytes": @([text lengthOfBytesUsingEncoding:NSUTF8StringEncoding]),
            @"p50_ms": sorted[sorted.count / 2],
            @"p95_ms": sorted[(NSUInteger)((double)(sorted.count - 1) * 0.95)],
            @"max_ms": sorted.lastObject, @"min_ms": sorted.firstObject,
            @"first_call_ms": @(firstCallMs),
            @"redact_only_p50_ms": sortedFirstPass[sortedFirstPass.count / 2],
            @"redact_only_p95_ms": sortedFirstPass[(NSUInteger)((double)(sortedFirstPass.count - 1) * 0.95)],
            @"placeholders": counts ?: @{}, @"second_pass_clean": @(secondPassClean),
            @"recall": recall, @"redacted_sample": [redacted substringToIndex:MIN((NSUInteger)240, redacted.length)]}];
    }
    NSArray *sortedAll = [allTimes sortedArrayUsingSelector:@selector(compare:)];
    return @{@"experiment": @"33.18", @"repeats": @(repeats),
             @"detector_footprint_delta_bytes": @(afterDetector - beforeDetector),
             @"peak_footprint_bytes": @(peak),
             @"overall_p50_ms": sortedAll[sortedAll.count / 2],
             @"overall_p95_ms": sortedAll[(NSUInteger)((double)(sortedAll.count - 1) * 0.95)],
             @"overall_max_ms": sortedAll.lastObject,
             @"items": itemRows};
}
