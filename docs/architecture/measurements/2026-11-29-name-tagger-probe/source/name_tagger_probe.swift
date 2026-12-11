// Probe: what NLTagger's name scheme finds in English and Polish, whether it
// re-tags redaction placeholders, what a handle pattern matches, and a rough
// macOS footprint and time reading. Synthetic text only.
import Foundation
import NaturalLanguage

func footprint() -> UInt64 {
    var info = task_vm_info_data_t()
    var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
    let kr = withUnsafeMutablePointer(to: &info) {
        $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
            task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
        }
    }
    return kr == KERN_SUCCESS ? info.phys_footprint : 0
}

let options: NLTagger.Options = [.omitWhitespace, .omitPunctuation, .joinNames]

func personalNames(_ tagger: NLTagger, _ text: String, language: NLLanguage? = nil) -> [String] {
    tagger.string = text
    if let language { tagger.setLanguage(language, range: text.startIndex..<text.endIndex) }
    var found: [String] = []
    tagger.enumerateTags(in: text.startIndex..<text.endIndex, unit: .word, scheme: .nameType, options: options) { tag, range in
        if tag == .personalName { found.append(String(text[range])) }
        return true
    }
    return found
}

print("os:", ProcessInfo.processInfo.operatingSystemVersionString)
for language in [NLLanguage.english, .polish, .german, .french] {
    let schemes = NLTagger.availableTagSchemes(for: .word, language: language).map(\.rawValue).sorted()
    print("schemes[\(language.rawValue)]:", schemes)
}

let before = footprint()
let tagger = NLTagger(tagSchemes: [.nameType])
let samples: [(String, String)] = [
    ("en", "Yesterday John Smith told Mary Johnson that the meeting in London moved to Friday."),
    ("en-placeholders", "Yesterday [NAME] told [NAME] that the meeting in London moved to Friday."),
    ("en-lowercase", "honestly elon musk and bill gates are both wrong about this"),
    ("en-isolated", "Mary Johnson"),
    ("pl", "Wczoraj Jan Kowalski powiedział Annie Nowak, że spotkanie w Warszawie przeniesiono na piątek."),
    ("pl-placeholders", "Wczoraj [NAME] powiedział [NAME], że spotkanie w Warszawie przeniesiono na piątek."),
]
for (label, text) in samples {
    print("names[\(label)]:", personalNames(tagger, text))
}
let polish = samples[4].1
print("dominant[pl]:", NLLanguageRecognizer.dominantLanguage(for: polish)?.rawValue ?? "none")
print("names[pl, language set]:", personalNames(tagger, polish, language: .polish))
let after = footprint()
print("footprint_bytes before:", before, "after first use:", after, "delta:", Int64(after) - Int64(before))

let handlePattern = #"(?<![\p{L}\p{N}_])@[\p{L}\p{N}_]+(?:[.\-][\p{L}\p{N}_]+)*"#
let handles = try! NSRegularExpression(pattern: handlePattern)
let handleText = "Thanks @jan_kowalski and @Ola.Nowak-1. Mail jan@example.com at @ 5pm, or @Zażółć. .@jack @@dup"
let matches = handles.matches(in: handleText, range: NSRange(handleText.startIndex..., in: handleText))
print("handles:", matches.map { String(handleText[Range($0.range, in: handleText)!]) })

func item(_ sentence: String) -> String {
    var text = ""
    while text.count < 2000 { text += sentence + " " }
    return String(text.prefix(2000))
}
func p95Milliseconds(_ text: String, repeats: Int) -> (Double, Double) {
    var samples: [Double] = []
    for _ in 0..<repeats {
        let start = clock_gettime_nsec_np(CLOCK_UPTIME_RAW)
        _ = personalNames(tagger, text)
        samples.append(Double(clock_gettime_nsec_np(CLOCK_UPTIME_RAW) - start) / 1e6)
    }
    samples.sort()
    return (samples[samples.count / 2], samples[Int(Double(samples.count) * 0.95)])
}
let english = item("John Smith wrote to Mary Johnson about the vote in London on Friday.")
let polishItem = item("Jan Kowalski napisał do Anny Nowak w sprawie głosowania w Warszawie w piątek.")
let (enMedian, enP95) = p95Milliseconds(english, repeats: 200)
let (plMedian, plP95) = p95Milliseconds(polishItem, repeats: 200)
print(String(format: "time_ms en 2000 chars median %.3f p95 %.3f; pl median %.3f p95 %.3f", enMedian, enP95, plMedian, plP95))
print("footprint_bytes after timing:", footprint())
