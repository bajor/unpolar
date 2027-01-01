import Darwin
import Foundation
import os

/// Cross-process cooperative model residency lock preventing simultaneous `DecisionEngine` weight
/// mapping between the containing app preview and Safari `.appex` (`072a`, `ADR-0072`).
///
/// Backed by atomic Darwin `open(O_EXLOCK | O_NONBLOCK)` on
/// `<AppGroupContainer>/Runtime/model-residency.lock` (outside `Sensitive/` so `Sensitive/` keeps
/// zero open FDs). Kernel-owned `O_EXLOCK` releases automatically on `close` or process exit/jetsam.
final class CrossProcessModelResidencyLock: Sendable {
    private let lockFileURLProvider: @Sendable () -> URL?
    private let heldFd = OSAllocatedUnfairLock<Int32?>(initialState: nil)

    init(containerURLProvider: @escaping @Sendable () -> URL?) {
        self.lockFileURLProvider = {
            guard let root = containerURLProvider() else { return nil }
            return
                root
                .appendingPathComponent("Runtime", isDirectory: true)
                .appendingPathComponent("model-residency.lock", isDirectory: false)
        }
    }

    deinit {
        release()
    }

    var isHeldBySelf: Bool {
        heldFd.withLock { $0 != nil }
    }

    /// Non-blocking acquire used by containing-app preview so it never overlaps a resident `.appex`.
    func tryAcquireNonBlocking() -> Bool {
        if isHeldBySelf { return true }
        guard let lockURL = lockFileURLProvider() else { return true }
        switch tryOpenExclusive(lockURL) {
        case .acquired(let descriptor):
            installHeldDescriptor(descriptor)
            return true
        case .busy, .failed:
            return false
        }
    }

    /// Bounded polling acquire used by `.appex` after posting the Darwin yield notification.
    /// Caps each sleep slice to the remaining time before `deadlineNs` so total wait never overshoots.
    func acquire(untilDeadlineNs deadlineNs: UInt64) -> Bool {
        if isHeldBySelf { return true }
        guard let lockURL = lockFileURLProvider() else { return true }
        while true {
            switch tryOpenExclusive(lockURL) {
            case .acquired(let descriptor):
                installHeldDescriptor(descriptor)
                return true
            case .failed:
                return false
            case .busy:
                let nowNs = DispatchTime.now().uptimeNanoseconds
                if nowNs >= deadlineNs {
                    return false
                }
                let remainingUs = max(1, (deadlineNs - nowNs) / 1_000)
                usleep(useconds_t(min(UInt64(10_000), remainingUs)))
            }
        }
    }

    /// Releases the cooperative residency lock immediately after `engine.unload()`.
    func release() {
        let fdToClose: Int32? = heldFd.withLock { current in
            let existing = current
            current = nil
            return existing
        }
        if let descriptor = fdToClose {
            Darwin.close(descriptor)
        }
    }

    private enum OpenLockOutcome {
        case acquired(Int32)
        case busy
        case failed
    }

    private func installHeldDescriptor(_ descriptor: Int32) {
        let duplicate: Int32? = heldFd.withLock { current in
            if current != nil { return descriptor }
            current = descriptor
            return nil
        }
        if let duplicate {
            Darwin.close(duplicate)
        }
    }

    private func tryOpenExclusive(_ lockURL: URL) -> OpenLockOutcome {
        let runtimeDir = lockURL.deletingLastPathComponent()
        try? FileManager.default.createDirectory(at: runtimeDir, withIntermediateDirectories: true)
        let flags = O_CREAT | O_RDWR | O_CLOEXEC | O_EXLOCK | O_NONBLOCK
        let descriptor = Darwin.open(lockURL.path, flags, S_IRUSR | S_IWUSR)
        if descriptor >= 0 {
            return .acquired(descriptor)
        }
        let err = errno
        return (err == EWOULDBLOCK || err == EAGAIN || err == EINTR) ? .busy : .failed
    }
}
