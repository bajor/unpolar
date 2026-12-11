// The iOS harness app: one bundle, three modes, so one signed bundle serves
// every device experiment of section 33.
//   --mode engine     (default) forwards the remaining arguments to the
//                     archived probe.c measurement harness (33.3, 33.10)
//   --mode redaction  NSDataDetector redaction speed and recall (33.18)
//   --mode openurl    opens a URL in Safari, which drives the extension
//                     handler's content script unattended (33.4, 33.9)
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

static void RunEngine(NSArray<NSString *> *arguments) {
    NSMutableArray<NSString *> *forwarded = [NSMutableArray arrayWithObject:@"probe"];
    for (NSUInteger index = 1; index < arguments.count; index++) {
        if ([arguments[index] isEqualToString:@"--mode"]) { index++; continue; }
        [forwarded addObject:arguments[index]];
    }
    int count = (int)forwarded.count;
    char **argv = calloc((size_t)count + 1, sizeof(char *));
    for (int index = 0; index < count; index++) argv[index] = strdup(forwarded[index].UTF8String);
    int status = probe_main(count, argv);
    fflush(stdout);
    printf("{\"event\":\"engine-mode-complete\",\"status\":%d}\n", status);
    fflush(stdout);
    exit(status);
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
