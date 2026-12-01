#ifndef SCIPY_SPARSE_CSGRAPH_DIJKSTRA_RADIX_HEAP_H
#define SCIPY_SPARSE_CSGRAPH_DIJKSTRA_RADIX_HEAP_H

#include <algorithm>
#include <array>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <functional>
#include <limits>
#include <queue>
#include <utility>
#include <vector>

namespace scipy::sparse::csgraph {

// Declare allocation-taking methods with `except +` in Cython, including the
// binary fallback. Cython's libcpp.queue declaration does not translate push.
using DijkstraBinaryHeap = std::priority_queue<std::pair<double, unsigned int>>;

inline bool dijkstra_radix_heap_supported() noexcept {
    if constexpr (sizeof(double) != sizeof(std::uint64_t)) {
        return false;
    } else {
        if (!std::numeric_limits<double>::is_iec559) {
            return false;
        }
        // IEEE arithmetic alone does not exclude mixed-endian encodings.
        const double one = 1.0;
        std::uint64_t bits;
        std::memcpy(&bits, &one, sizeof(bits));
        return bits == UINT64_C(0x3ff0000000000000);
    }
}

// A monotone priority queue with the same {-distance, vertex} interface as
// std::priority_queue<std::pair<double, unsigned int>>. All inserted distances
// must be finite, nonnegative, and no smaller than the last extracted distance.
// Equal-distance vertices may be returned in any order.
//
// For nonnegative IEEE binary64 values, the unsigned bit representations have
// the same order as the values. Bucket i groups keys whose highest differing
// bit from last_ is i - 1; bucket 0 contains keys equal to last_. When bucket 0
// is empty, the first nonempty bucket contains the global minimum. Rebase last_
// to that minimum and redistribute its entries into strictly lower buckets.
// Thus each entry moves at most 64 times before extraction.
class DijkstraRadixHeap {
public:
    using value_type = std::pair<double, unsigned int>;

    DijkstraRadixHeap() noexcept = default;

    bool empty() const noexcept { return size() == 0; }
    std::size_t size() const noexcept {
        return binary_mode_ ? binary_heap_.size() : size_;
    }

    bool binary_mode() const noexcept { return binary_mode_; }
    DijkstraBinaryHeap& binary_heap() noexcept {
        assert(binary_mode_);
        return binary_heap_;
    }

    void push(const value_type& value) {
        if (binary_mode_) {
            binary_heap_.push(value);
            return;
        } else {
            // Normalize signed zero; a drained queue can begin another source.
            const double distance = value.first == 0.0 ? 0.0 : -value.first;
            const auto key = to_key(distance);
            if (empty() && key == 0) {
                last_ = 0;
            }
            assert(key >= last_);
            const auto target = bucket_index(key ^ last_);
            buckets_[target].emplace_back(key, value.second);
            nonempty_mask_ |= UINT64_C(1) << target;
            const auto maximum = std::numeric_limits<std::size_t>::max();
            work_credit_ = work_credit_ > maximum - redistribution_budget_
                ? maximum : work_credit_ + redistribution_budget_;
        }
        ++size_;
        peak_size_ = std::max(peak_size_, size_);
    }

    value_type top() {
        assert(!empty());
        if (binary_mode_) {
            return binary_heap_.top();
        }
        if (buckets_[0].empty()) {
            // A binary heap avoids radix rebasing for a persistently tiny
            // frontier. Delay the decision to observe initial graph growth.
            if (peak_size_ <= 4 && narrow_extractions_ >= 256) {
                switch_to_binary();
                return binary_heap_.top();
            }
            assert(nonempty_mask_ != 0);
            const auto lowest = nonempty_mask_ & -nonempty_mask_;
            const auto i = bucket_index(lowest) - 1;
            auto& bucket = buckets_[i];
            if (bucket.size() > work_credit_) {
                switch_to_binary();
                return binary_heap_.top();
            }
            work_credit_ -= bucket.size();
            last_ = std::numeric_limits<std::uint64_t>::max();
            for (const auto& value : bucket) {
                last_ = std::min(last_, value.first);
            }
            const auto moved = bucket.size();
            std::uint64_t redistributed_mask = 0;
            for (const auto& value : bucket) {
                const auto target = bucket_index(value.first ^ last_);
                buckets_[target].push_back(value);
                redistributed_mask |= UINT64_C(1) << target;
            }
            // The first nonempty source bucket has no occupied lower
            // buckets. Destination sizes therefore count just these moves.
            bool poor = false;
            if (moved >= 64) {
                auto mask = redistributed_mask & ~UINT64_C(1);
                const auto retained = moved - moved / 8;
                while (mask != 0) {
                    const auto lowest = mask & -mask;
                    const auto target = bucket_index(lowest) - 1;
                    if (buckets_[target].size() >= retained) {
                        poor = true;
                        break;
                    }
                    mask &= mask - 1;
                }
            }
            poor_rebases_ = poor ? poor_rebases_ + 1 : 0;
            bucket.clear();
            nonempty_mask_ = (nonempty_mask_ & ~(UINT64_C(1) << i))
                | redistributed_mask;
            // Otherwise each radix level can retain a full queue's storage.
            // Bound empty-bucket retention while caching small allocations.
            const std::size_t retained_limit =
                std::max<std::size_t>(64, peak_size_ / buckets_.size());
            if (bucket.capacity() > retained_limit) {
                std::vector<entry_type>().swap(bucket);
            }
            if (poor_rebases_ >= 2) {
                switch_to_binary();
                return binary_heap_.top();
            }
        }
        const auto& value = buckets_[0].back();
        return {-from_key(value.first), value.second};
    }

    void pop() noexcept {
        // As for std::priority_queue, the caller must not pop an empty queue.
        // The Dijkstra loop always calls top() immediately before pop().
        assert(!empty());
        if (binary_mode_) {
            binary_heap_.pop();
            return;
        } else {
            assert(!buckets_[0].empty());
            if (peak_size_ <= 4) {
                ++narrow_extractions_;
            }
            buckets_[0].pop_back();
            if (buckets_[0].empty()) {
                nonempty_mask_ &= ~UINT64_C(1);
            }
        }
        --size_;
    }

private:
    using entry_type = std::pair<std::uint64_t, unsigned int>;
    // Finite nonnegative keys have a clear sign bit, so only 64 buckets
    // (including bucket zero) are needed.
    std::array<std::vector<entry_type>, 64> buckets_;
    std::uint64_t last_ = 0;
    std::uint64_t nonempty_mask_ = 0;
    std::size_t size_ = 0;
    std::size_t peak_size_ = 0;
    std::size_t narrow_extractions_ = 0;
    unsigned int poor_rebases_ = 0;
    // Each successful insertion buys a fixed amount of redistribution work.
    // The fallback persists when the queue is reused for another source.
    static constexpr std::size_t redistribution_budget_ = 16;
    std::size_t work_credit_ = 0;
    bool binary_mode_ = false;
    DijkstraBinaryHeap binary_heap_;

    void switch_to_binary() {
        std::vector<value_type> entries;
        entries.reserve(size_);
        for (const auto& bucket : buckets_) {
            for (const auto& value : bucket) {
                entries.emplace_back(-from_key(value.first), value.second);
            }
        }
        // Moving the vector into priority_queue performs linear-time heapify.
        binary_heap_ = DijkstraBinaryHeap(std::less<value_type>(),
                                          std::move(entries));
        for (auto& bucket : buckets_) {
            std::vector<entry_type>().swap(bucket);
        }
        nonempty_mask_ = 0;
        size_ = 0;
        binary_mode_ = true;
    }

    static std::uint64_t to_key(double value) noexcept {
        std::uint64_t key;
        std::memcpy(&key, &value, sizeof(key));
        return key;
    }

    static double from_key(std::uint64_t key) noexcept {
        double value;
        std::memcpy(&value, &key, sizeof(value));
        return value;
    }

    static unsigned int bucket_index(std::uint64_t difference) noexcept {
        if (difference == 0) {
            return 0;
        }
#if defined(__GNUC__) || defined(__clang__)
        return 64 - static_cast<unsigned int>(__builtin_clzll(difference));
#else
        // Portable C++17 fallback; std::countl_zero requires C++20.
        unsigned int result = 1;
        if (difference >> 32) { difference >>= 32; result += 32; }
        if (difference >> 16) { difference >>= 16; result += 16; }
        if (difference >> 8) { difference >>= 8; result += 8; }
        if (difference >> 4) { difference >>= 4; result += 4; }
        if (difference >> 2) { difference >>= 2; result += 2; }
        if (difference >> 1) { result += 1; }
        return result;
#endif
    }
};

}  // namespace scipy::sparse::csgraph
#endif
