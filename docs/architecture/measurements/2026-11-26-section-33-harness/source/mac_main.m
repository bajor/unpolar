// The macOS host runner for the redaction measurement (33.18 host row).
#import <Foundation/Foundation.h>

extern NSDictionary *RedactionMeasure(NSString *fixturesPath, int repeats);

int main(int argc, char **argv) {
    @autoreleasepool {
        NSString *fixtures = nil, *out = nil;
        int repeats = 200;
        for (int index = 1; index + 1 < argc; index++) {
            if (strcmp(argv[index], "--fixtures") == 0) fixtures = @(argv[index + 1]);
            else if (strcmp(argv[index], "--out") == 0) out = @(argv[index + 1]);
            else if (strcmp(argv[index], "--repeats") == 0) repeats = atoi(argv[index + 1]);
        }
        NSDictionary *result = RedactionMeasure(fixtures, repeats);
        NSMutableDictionary *record = [result mutableCopy];
        record[@"process"] = @"host";
        record[@"system_version"] = [[NSProcessInfo processInfo] operatingSystemVersionString];
        record[@"locale"] = [[NSLocale currentLocale] localeIdentifier];
        NSError *error = nil;
        NSData *data = [NSJSONSerialization dataWithJSONObject:record
            options:NSJSONWritingPrettyPrinted | NSJSONWritingSortedKeys error:&error];
        if (!data) { fprintf(stderr, "%s\n", error.description.UTF8String); return 1; }
        if (out) {
            NSError *writeError = nil;
            if (![data writeToFile:out options:0 error:&writeError])
                fprintf(stderr, "write failed: %s\n", writeError.description.UTF8String);
        }
        printf("%s\n", [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding].UTF8String);
        return 0;
    }
}
