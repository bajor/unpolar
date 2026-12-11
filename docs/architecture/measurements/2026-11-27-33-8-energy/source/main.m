// The iOS harness app: one bundle, four modes, so one signed bundle serves
// every device experiment of section 33.
//   --mode engine     (default) forwards the remaining arguments to the
//                     archived probe.c measurement harness (33.3, 33.10)
//   --mode redaction  NSDataDetector redaction speed and recall (33.18)
//   --mode openurl    opens a URL in Safari, which drives the extension
//                     handler's content script unattended (33.4, 33.9)
//   --mode energy     the same engine case with battery and thermal samples
//                     around it (33.8). It is the ONLY mode that carries a
//                     window, because battery monitoring needs a live
//                     UIApplication, so no footprint it reports may be
//                     quoted as a peak: the window costs about 9.8 MB.
// A foreground UIApplication with the idle timer disabled keeps a case alive:
// the UI-less build of M-2026-11-24 was suspended after 20 to 30 seconds.
#import <UIKit/UIKit.h>
#import <sys/sysctl.h>

extern int probe_main(int argc, char **argv);
extern int tokbeside_main(int argc, char **argv);
extern NSDictionary *RedactionMeasure(NSString *fixturesPath, int repeats);

static NSString *ArgumentValue(NSArray<NSString *> *arguments, NSString *flag, NSString *fallback) {
    NSUInteger index = [arguments indexOfObject:flag];
    if (index != NSNotFound && index + 1 < arguments.count) return arguments[index + 1];
    return fallback;
}

static NSString *ResolveInContainer(NSString *path) {
    if ([path hasPrefix:@"/"]) return path;
    return [NSHomeDirectory() stringByAppendingPathComponent:path];
}

// Forwards to a measurement that takes the same argument style as probe.c.
static void RunForwarded(NSArray<NSString *> *arguments, int (*entry)(int, char **)) {
    NSMutableArray<NSString *> *forwarded = [NSMutableArray arrayWithObject:@"probe"];
    for (NSUInteger index = 1; index < arguments.count; index++) {
        if ([arguments[index] isEqualToString:@"--mode"]) { index++; continue; }
        [forwarded addObject:arguments[index]];
    }
    int count = (int)forwarded.count;
    char **argv = calloc((size_t)count + 1, sizeof(char *));
    for (int index = 0; index < count; index++) argv[index] = strdup(forwarded[index].UTF8String);
    int status = entry(count, argv);
    fflush(stdout);
    printf("{\"event\":\"mode-complete\",\"status\":%d}\n", status);
    fflush(stdout);
    exit(status);
}

// Runs the engine case and returns its status. The energy mode needs the
// case to finish without ending the process, so it can take its last sample.
static int RunEngineCase(NSArray<NSString *> *arguments) {
    NSMutableArray<NSString *> *forwarded = [NSMutableArray arrayWithObject:@"probe"];
    for (NSUInteger index = 1; index < arguments.count; index++) {
        if ([arguments[index] isEqualToString:@"--mode"] ||
            [arguments[index] isEqualToString:@"--energy-out"] ||
            [arguments[index] isEqualToString:@"--sample-seconds"]) { index++; continue; }
        [forwarded addObject:arguments[index]];
    }
    int count = (int)forwarded.count;
    char **argv = calloc((size_t)count + 1, sizeof(char *));
    for (int index = 0; index < count; index++) argv[index] = strdup(forwarded[index].UTF8String);
    int status = probe_main(count, argv);
    fflush(stdout);
    printf("{\"event\":\"engine-mode-complete\",\"status\":%d}\n", status);
    fflush(stdout);
    return status;
}

static void RunEngine(NSArray<NSString *> *arguments) {
    exit(RunEngineCase(arguments));
}

static void RunRedaction(NSArray<NSString *> *arguments) {
    NSString *fixtures = ResolveInContainer(ArgumentValue(arguments, @"--fixtures", @"Documents/priv-fixtures.json"));
    NSString *out = ResolveInContainer(ArgumentValue(arguments, @"--out", @"Documents/redaction.json"));
    int repeats = [ArgumentValue(arguments, @"--repeats", @"200") intValue];
    NSDictionary *result = RedactionMeasure(fixtures, repeats);
    NSMutableDictionary *record = [result mutableCopy];
    char machine[64] = {0};
    size_t machineSize = sizeof(machine);
    sysctlbyname("hw.machine", machine, &machineSize, NULL, 0);
    record[@"device_model"] = @(machine);
    record[@"system_version"] = [[NSProcessInfo processInfo] operatingSystemVersionString];
    record[@"process"] = @"app";
    NSError *error = nil;
    NSData *data = [NSJSONSerialization dataWithJSONObject:record
        options:NSJSONWritingPrettyPrinted | NSJSONWritingSortedKeys error:&error];
    if (data) {
        { NSError *writeError = nil; if (![data writeToFile:out options:0 error:&writeError]) printf("{\"write_error\":\"%s\"}\n", writeError.description.UTF8String); }
        printf("%s\n", [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding].UTF8String);
    } else {
        printf("{\"error\":\"%s\"}\n", error.description.UTF8String);
    }
    fflush(stdout);
    exit(data ? 0 : 1);
}

// Creates and reports the app group container both processes share, so the host
// can stage the model where the handler reads it.
static void RunGroup(NSArray<NSString *> *arguments) {
    NSString *group = ArgumentValue(arguments, @"--group", @"group.org.unpolar.HandlerMemoryProbe");
    NSURL *container = [[NSFileManager defaultManager]
        containerURLForSecurityApplicationGroupIdentifier:group];
    printf("{\"event\":\"group\",\"identifier\":\"%s\",\"path\":\"%s\"}\n",
           group.UTF8String, container ? container.path.UTF8String : "(none)");
    if (container) {
        NSString *caches = [container.path stringByAppendingPathComponent:@"Library/Caches"];
        [[NSFileManager defaultManager] createDirectoryAtPath:caches
            withIntermediateDirectories:YES attributes:nil error:nil];
        NSArray *entries = [[NSFileManager defaultManager] contentsOfDirectoryAtPath:caches error:nil];
        printf("{\"event\":\"group-caches\",\"entries\":%lu}\n", (unsigned long)entries.count);
    }
    fflush(stdout);
    exit(container ? 0 : 1);
}

static void RunOpenURL(NSArray<NSString *> *arguments) {
    NSString *target = ArgumentValue(arguments, @"--url", @"https://example.com/#probe-baseline");
    printf("{\"event\":\"opening\",\"url\":\"%s\"}\n", target.UTF8String);
    fflush(stdout);
    dispatch_async(dispatch_get_main_queue(), ^{
        [[UIApplication sharedApplication] openURL:[NSURL URLWithString:target]
            options:@{} completionHandler:^(BOOL success) {
                printf("{\"event\":\"opened\",\"success\":%s}\n", success ? "true" : "false");
                fflush(stdout);
                // Leave Safari in front and end the launch, so a case can be
                // driven from the host without a hanging console session.
                dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(2 * NSEC_PER_SEC)),
                               dispatch_get_main_queue(), ^{ exit(success ? 0 : 1); });
            }];
    });
}

// 33.8: a sustained session on battery. The engine case runs exactly as in
// any other mode; this only samples what the energy row needs around it.
// Battery level needs a live UIApplication, so this mode carries a window,
// whose 9.8 MB are irrelevant to an energy reading and fatal to a footprint
// one, which is why no footprint from this mode may be quoted as a peak.
static FILE *g_energy_out = NULL;

static void EnergySample(NSString *phase, int sampleIndex) {
    UIDevice *device = UIDevice.currentDevice;
    NSProcessInfo *process = NSProcessInfo.processInfo;
    static const char *thermalNames[] = {"nominal", "fair", "serious", "unknown"};
    static const char *stateNames[] = {"unknown", "unplugged", "charging", "full"};
    NSInteger thermal = process.thermalState;
    NSInteger batteryState = device.batteryState;
    if (g_energy_out == NULL) return;
    // batteryLevel is -1.0 when monitoring is off or the level is unknown.
    // Writing it as a level would turn a failure into a 180-point delta, so
    // it is emitted as null and the reader must treat the sample as missing.
    float level = device.batteryLevel;
    char levelText[32];
    if (level < 0.0f) snprintf(levelText, sizeof(levelText), "null");
    else snprintf(levelText, sizeof(levelText), "%.4f", level);
    fprintf(g_energy_out,
            "{\"event\":\"energy-sample\",\"phase\":\"%s\",\"sample\":%d,"
            "\"battery_level\":%s,\"battery_state\":\"%s\",\"thermal_state\":\"%s\","
            "\"low_power_mode\":%s,\"uptime_s\":%.1f}\n",
            phase.UTF8String, sampleIndex, levelText,
            stateNames[(batteryState >= 0 && batteryState <= 3) ? batteryState : 0],
            thermalNames[(thermal >= 0 && thermal <= 3) ? thermal : 3],
            process.isLowPowerModeEnabled ? "true" : "false",
            process.systemUptime);
    fflush(g_energy_out);
}

static void RunEnergy(NSArray<NSString *> *arguments) {
    NSString *out = ResolveInContainer(ArgumentValue(arguments, @"--energy-out", @"Documents/energy.jsonl"));
    g_energy_out = fopen(out.UTF8String, "w");
    if (g_energy_out == NULL) {
        printf("{\"event\":\"energy-out-unwritable\",\"path\":\"%s\"}\n", out.UTF8String);
        fflush(stdout);
        exit(2);  // a 33-minute case that writes no sample is worse than no run
    }
    NSString *intervalText = ArgumentValue(arguments, @"--sample-seconds", @"15");
    double interval = intervalText.doubleValue;
    if (interval <= 0) {
        printf("{\"event\":\"bad-sample-seconds\",\"value\":\"%s\"}\n", intervalText.UTF8String);
        fflush(stdout);
        exit(2);  // 0 would arm a timer that fires as fast as it can
    }
    UIDevice.currentDevice.batteryMonitoringEnabled = YES;
    // Battery monitoring reports -1.0 until the run loop has turned once, so
    // the first sample is taken from the timer rather than inline.

    EnergySample(@"before", 0);
    __block int sampleIndex = 1;
    dispatch_source_t timer = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0,
                                                     dispatch_get_main_queue());
    dispatch_source_set_timer(timer, dispatch_time(DISPATCH_TIME_NOW, (int64_t)(interval * NSEC_PER_SEC)),
                              (uint64_t)(interval * NSEC_PER_SEC), (uint64_t)(NSEC_PER_SEC / 10));
    // The main queue is serial and the cancel below orders behind any
    // queued firing, so no extra flag is needed to stop sampling.
    dispatch_source_set_event_handler(timer, ^{
        EnergySample(@"during", sampleIndex++);
    });
    dispatch_resume(timer);

    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        // probe_main returns non-zero on bad arguments and on load or fixture
        // failures. Exiting 0 regardless would hand an unattended lab the
        // false success this experiment's own section 6 warns about.
        int status = RunEngineCase(arguments);
        dispatch_async(dispatch_get_main_queue(), ^{
            dispatch_source_cancel(timer);
            EnergySample(@"after", sampleIndex);
            if (g_energy_out) fclose(g_energy_out);
            exit(status);
        });
    });
}

@interface ProbeDelegate : UIResponder <UIApplicationDelegate>
@property (nonatomic, strong) UIWindow *window;
@end

@implementation ProbeDelegate

- (BOOL)application:(UIApplication *)application
    didFinishLaunchingWithOptions:(NSDictionary *)options {
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *controller = [[UIViewController alloc] init];
    controller.view.backgroundColor = UIColor.blackColor;
    UILabel *label = [[UILabel alloc] initWithFrame:CGRectInset(controller.view.bounds, 24, 24)];
    label.numberOfLines = 0;
    label.textColor = UIColor.greenColor;
    label.font = [UIFont monospacedSystemFontOfSize:13 weight:UIFontWeightRegular];
    label.text = @"unpolar section 33 harness\nrunning a case";
    [controller.view addSubview:label];
    self.window.rootViewController = controller;
    [self.window makeKeyAndVisible];
    application.idleTimerDisabled = YES;  // the device must not lock mid-case

    NSArray<NSString *> *arguments = [[NSProcessInfo processInfo] arguments];
    NSString *mode = ArgumentValue(arguments, @"--mode", @"engine");
    label.text = [NSString stringWithFormat:@"unpolar section 33 harness\nmode: %@", mode];
    if ([mode isEqualToString:@"openurl"]) {
        RunOpenURL(arguments);
        return YES;
    }
    if ([mode isEqualToString:@"energy"]) {
        RunEnergy(arguments);
        return YES;
    }
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        RunEngine(arguments);  // --mode engine-ui: the same case inside a window
    });
    return YES;
}

@end

int main(int argc, char *argv[]) {
    @autoreleasepool {
        NSArray<NSString *> *arguments = [[NSProcessInfo processInfo] arguments];
        NSString *mode = ArgumentValue(arguments, @"--mode", @"engine");
        // The faithful shapes run with no UIApplication at all, as the archived
        // harness did: a window and its scene charge the footprint being measured.
        if ([mode isEqualToString:@"engine"]) { RunEngine(arguments); return 0; }
        if ([mode isEqualToString:@"redaction"]) { RunRedaction(arguments); return 0; }
        if ([mode isEqualToString:@"group"]) { RunGroup(arguments); return 0; }
        if ([mode isEqualToString:@"tokbeside"]) { RunForwarded(arguments, tokbeside_main); return 0; }
        return UIApplicationMain(argc, argv, nil, NSStringFromClass(ProbeDelegate.class));
    }
}
