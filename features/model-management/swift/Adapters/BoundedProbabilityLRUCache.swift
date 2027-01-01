import Foundation
import ModelManagementDomain
import SharedContracts
import os

/// Bounded, thread-safe, in-memory LRU probability cache (`section 9`, `PERF-03`, `PERF-05`, `072a-bdd` B4).
///
/// Stores calibrated probabilities only (never cover decisions) and enforces both an entry cap
/// (`DecisionSettings.cacheEntries`, where `0` disables and clears immediately) and a hard byte
/// ceiling (`2.0 MiB` `result-cache` ledger bound). Uses an index-linked value-type arena so
/// storage is strictly `Sendable` with zero reference cycles and O(1) LRU operations.
public final class BoundedProbabilityLRUCache: Sendable {
    public static let defaultMaxBytes = 2 * 1024 * 1024

    private struct Slot: Sendable {
        let key: ProbabilityCacheKey
        var entry: ProbabilityCacheEntry
        var prev: Int?
        var next: Int?
    }

    private struct Storage: Sendable {
        var slots: [Slot?] = []
        var freeIndices: [Int] = []
        var indexByKey: [ProbabilityCacheKey: Int] = [:]
        var head: Int?
        var tail: Int?
        var totalBytes: Int = 0
        var maxEntries: Int
        let maxBytes: Int
    }

    private let lock: OSAllocatedUnfairLock<Storage>

    public init(maxEntries: Int = 500, maxBytes: Int = BoundedProbabilityLRUCache.defaultMaxBytes) {
        let clampedEntries = max(0, maxEntries)
        let clampedBytes = max(1, maxBytes)
        self.lock = OSAllocatedUnfairLock(
            initialState: Storage(maxEntries: clampedEntries, maxBytes: clampedBytes)
        )
    }

    public var count: Int {
        lock.withLock { $0.indexByKey.count }
    }

    public var estimatedBytes: Int {
        lock.withLock { $0.totalBytes }
    }

    public var maxEntries: Int {
        lock.withLock { $0.maxEntries }
    }

    public var maxBytes: Int {
        lock.withLock { $0.maxBytes }
    }

    /// Looks up `key` and promotes it to most-recently-used on hit.
    public func get(_ key: ProbabilityCacheKey) -> ProbabilityCacheEntry? {
        lock.withLock { storage in
            guard storage.maxEntries > 0,
                let idx = storage.indexByKey[key],
                let slot = storage.slots[idx]
            else {
                return nil
            }
            Self.moveToHead(idx, in: &storage)
            return slot.entry
        }
    }

    /// Inserts or updates `key` at most-recently-used and evicts least-recently-used entries
    /// until both `maxEntries` and `maxBytes` bounds hold, returning the eviction count.
    @discardableResult
    public func put(_ key: ProbabilityCacheKey, entry: ProbabilityCacheEntry) -> Int {
        lock.withLock { storage in
            guard storage.maxEntries > 0, entry.estimatedBytes <= storage.maxBytes else {
                return 0
            }
            if let existingIdx = storage.indexByKey[key], var existing = storage.slots[existingIdx] {
                storage.totalBytes -= existing.entry.estimatedBytes
                existing.entry = entry
                storage.slots[existingIdx] = existing
                storage.totalBytes += entry.estimatedBytes
                Self.moveToHead(existingIdx, in: &storage)
            } else {
                let idx = Self.allocateSlot(
                    Slot(key: key, entry: entry, prev: nil, next: nil),
                    in: &storage
                )
                storage.indexByKey[key] = idx
                storage.totalBytes += entry.estimatedBytes
                Self.insertAtHead(idx, in: &storage)
            }
            return Self.trim(&storage)
        }
    }

    /// Applies an updated `cacheEntries` cap immediately, returning evicted entries.
    @discardableResult
    public func updateMaxEntries(_ newMaxEntries: Int) -> Int {
        lock.withLock { storage in
            let clamped = max(0, newMaxEntries)
            storage.maxEntries = clamped
            if clamped == 0 {
                let dropped = storage.indexByKey.count
                Self.clearStorage(&storage)
                return dropped
            }
            return Self.trim(&storage)
        }
    }

    /// Drops every cached entry immediately under OS memory pressure (`ADR-0072`), returning dropped count.
    @discardableResult
    public func dropAllForMemoryPressure() -> Int {
        lock.withLock { storage in
            let dropped = storage.indexByKey.count
            Self.clearStorage(&storage)
            return dropped
        }
    }

    public func clear() {
        lock.withLock { storage in
            Self.clearStorage(&storage)
        }
    }

    private static func clearStorage(_ storage: inout Storage) {
        storage.slots.removeAll(keepingCapacity: false)
        storage.freeIndices.removeAll(keepingCapacity: false)
        storage.indexByKey.removeAll(keepingCapacity: false)
        storage.head = nil
        storage.tail = nil
        storage.totalBytes = 0
    }

    private static func allocateSlot(_ slot: Slot, in storage: inout Storage) -> Int {
        if let recycled = storage.freeIndices.popLast() {
            storage.slots[recycled] = slot
            return recycled
        }
        let idx = storage.slots.count
        storage.slots.append(slot)
        return idx
    }

    private static func trim(_ storage: inout Storage) -> Int {
        var evicted = 0
        while storage.indexByKey.count > storage.maxEntries || storage.totalBytes > storage.maxBytes {
            guard let lruIdx = storage.tail, let lru = storage.slots[lruIdx] else { break }
            removeSlot(lruIdx, from: &storage)
            storage.indexByKey.removeValue(forKey: lru.key)
            storage.slots[lruIdx] = nil
            storage.freeIndices.append(lruIdx)
            storage.totalBytes = max(0, storage.totalBytes - lru.entry.estimatedBytes)
            evicted += 1
        }
        return evicted
    }

    private static func insertAtHead(_ idx: Int, in storage: inout Storage) {
        guard var slot = storage.slots[idx] else { return }
        let oldHead = storage.head
        slot.prev = nil
        slot.next = oldHead
        storage.slots[idx] = slot
        if let oldHead, var oldHeadSlot = storage.slots[oldHead] {
            oldHeadSlot.prev = idx
            storage.slots[oldHead] = oldHeadSlot
        }
        storage.head = idx
        if storage.tail == nil {
            storage.tail = idx
        }
    }

    private static func removeSlot(_ idx: Int, from storage: inout Storage) {
        guard var slot = storage.slots[idx] else { return }
        let prevIdx = slot.prev
        let nextIdx = slot.next
        if let prevIdx, var prevSlot = storage.slots[prevIdx] {
            prevSlot.next = nextIdx
            storage.slots[prevIdx] = prevSlot
        } else {
            storage.head = nextIdx
        }
        if let nextIdx, var nextSlot = storage.slots[nextIdx] {
            nextSlot.prev = prevIdx
            storage.slots[nextIdx] = nextSlot
        } else {
            storage.tail = prevIdx
        }
        slot.prev = nil
        slot.next = nil
        storage.slots[idx] = slot
    }

    private static func moveToHead(_ idx: Int, in storage: inout Storage) {
        guard storage.head != idx else { return }
        removeSlot(idx, from: &storage)
        insertAtHead(idx, in: &storage)
    }
}
