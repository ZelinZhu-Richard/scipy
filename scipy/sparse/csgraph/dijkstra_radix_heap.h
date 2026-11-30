#ifndef SCIPY_SPARSE_CSGRAPH_DIJKSTRA_RADIX_HEAP_H
#define SCIPY_SPARSE_CSGRAPH_DIJKSTRA_RADIX_HEAP_H

#include <algorithm>
#include <array>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstring>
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

    bool empty() const noexcept { return size_ == 0; }
    std::size_t size() const noexcept { return size_; }

    void push(const value_type& value) {
        // Normalize either signed zero to the unsigned representation of +0.
        const double distance = value.first == 0.0 ? 0.0 : -value.first;
        const auto key = to_key(distance);
        // A drained queue may be reused for another source beginning at zero.
        if (empty() && key == 0) {
            last_ = 0;
        }
        assert(key >= last_);
        buckets_[bucket_index(key ^ last_)].emplace_back(key, value.second);
        ++size_;
    }

    value_type top() {
        assert(!empty());
        if (buckets_[0].empty()) {
            std::size_t i = 1;
            while (buckets_[i].empty()) {
                ++i;
            }
            auto& bucket = buckets_[i];
            last_ = std::numeric_limits<std::uint64_t>::max();
            for (const auto& value : bucket) {
                last_ = std::min(last_, value.first);
            }
            for (const auto& value : bucket) {
                buckets_[bucket_index(value.first ^ last_)].push_back(value);
            }
            bucket.clear();
        }
        const auto& value = buckets_[0].back();
        return {-from_key(value.first), value.second};
    }

    void pop() noexcept {
        // As for std::priority_queue, the caller must not pop an empty queue.
        // The Dijkstra loop always calls top() immediately before pop().
        assert(!buckets_[0].empty());
        buckets_[0].pop_back();
        --size_;
    }

private:
    using entry_type = std::pair<std::uint64_t, unsigned int>;
    std::array<std::vector<entry_type>, 65> buckets_;
    std::uint64_t last_ = 0;
    std::size_t size_ = 0;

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
