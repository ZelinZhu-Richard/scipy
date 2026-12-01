// Independent correctness and sanitizer stress for DijkstraRadixHeap.
// Compile with the runner in this directory, which also forces the portable
// bucket-index implementation without modifying the production header.
#include "dijkstra_radix_heap.h"

#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <limits>
#include <queue>
#include <random>
#include <stdexcept>
#include <utility>
#include <vector>

namespace {

using Heap = scipy::sparse::csgraph::DijkstraRadixHeap;
using Item = Heap::value_type;

void require(bool condition, const char* message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

double from_bits(std::uint64_t bits) {
    double value;
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

class Oracle {
public:
    explicit Oracle(Heap& heap) : heap_(heap) {}

    void push(double distance) {
        require(std::isfinite(distance) && distance >= last_,
                "test generated a non-monotone or nonfinite key");
        unsigned int id = static_cast<unsigned int>(distances_.size());
        distances_.push_back(distance);
        popped_.push_back(false);
        heap_.push({-distance, id});
        reference_.push({-distance, id});
        require(heap_.size() == reference_.size(), "size mismatch after push");
    }

    double pop() {
        require(!reference_.empty(), "empty oracle pop");
        const Item actual = heap_.top();
        require(actual == heap_.top(), "top changed without mutation");
        require(actual.first == reference_.top().first,
                "radix pop is not a global minimum");
        require(actual.second < distances_.size(), "invalid vertex index");
        require(!popped_[actual.second], "duplicate extraction");
        require(-actual.first == distances_[actual.second],
                "distance and vertex association changed");
        popped_[actual.second] = true;
        last_ = -actual.first;
        heap_.pop();
        reference_.pop();
        ++extractions_;
        require(heap_.size() == reference_.size(), "size mismatch after pop");
        return last_;
    }

    void drain() {
        while (!reference_.empty()) {
            pop();
        }
        require(heap_.empty(), "heap did not drain");
        for (bool value : popped_) {
            require(value, "an inserted vertex was lost");
        }
    }

    bool empty() const { return reference_.empty(); }
    std::size_t extractions() const { return extractions_; }
    std::size_t insertions() const { return distances_.size(); }

private:
    Heap& heap_;
    std::priority_queue<Item> reference_;
    std::vector<double> distances_;
    std::vector<bool> popped_;
    double last_ = 0;
    std::size_t extractions_ = 0;
};

}  // namespace

int main() {
    require(scipy::sparse::csgraph::dijkstra_radix_heap_supported(),
            "stress runner requires supported binary64 representation");
    std::mt19937_64 rng(718304);
    Heap heap;
    std::size_t total = 0;
    std::size_t runs = 0;
    for (int round = 0; round < 40; ++round) {
        Oracle oracle(heap);
        // Every reused Dijkstra queue starts with a zero source.
        oracle.push(round % 2 == 0 ? 0.0 : -0.0);
        oracle.push(std::numeric_limits<double>::denorm_min());
        oracle.push(std::numeric_limits<double>::min());
        oracle.push(std::numeric_limits<double>::max());
        for (unsigned int i = 0; i < 3000; ++i) {
            double distance;
            switch (round % 4) {
            case 0:
                // Every finite, nonnegative binary64 encoding is eligible.
                distance = from_bits(rng() % UINT64_C(0x7ff0000000000000));
                break;
            case 1:
                // Dense mantissa range forces repeated low-bit redistribution.
                distance = from_bits(UINT64_C(0x3ff0000000000000)
                                     + (rng() & UINT64_C(0xfffff)));
                break;
            case 2:
                distance = static_cast<double>(rng() % 4096);
                break;
            default:
                distance = i % 2 == 0 ? 0.0 : -0.0;
                break;
            }
            oracle.push(distance);
        }
        oracle.drain();
        total += oracle.extractions();
        ++runs;
    }
    // Interleave insertion and extraction as Dijkstra does. Keys may remain
    // equal through zero edges or rounding, or jump across the exponent range.
    for (int round = 0; round < 4; ++round) {
        Oracle oracle(heap);
        oracle.push(0.0);
        while (!oracle.empty()) {
            double distance = oracle.pop();
            if (oracle.insertions() < 30'000) {
                const unsigned int count = 1 + rng() % 3;
                for (unsigned int i = 0; i < count; ++i) {
                    const double increment = (rng() % 5 == 0) ? 0.0 :
                        from_bits(rng() % UINT64_C(0x7ff0000000000000));
                    const double candidate = distance + increment;
                    if (std::isfinite(candidate)) {
                        oracle.push(candidate);
                    }
                }
            }
        }
        oracle.drain();
        total += oracle.extractions();
        ++runs;
    }
    Heap adversarial;
    for (int round = 0; round < 2; ++round) {
        Oracle oracle(adversarial);
        oracle.push(0.0);
#ifdef SCIPY_EXPECT_ADAPTIVE_FALLBACK
        if (round != 0) {
            require(adversarial.experimental_binary_mode(),
                    "binary fallback did not persist into another source");
        }
#endif
        for (unsigned int i = 0; i < 4096; ++i) {
            oracle.push(std::numeric_limits<double>::max());
        }
        const std::uint64_t maximum = UINT64_C(0x7fefffffffffffff);
        std::uint64_t previous = 0;
        for (int bit = 62; bit > 0; --bit) {
            const auto prefix = maximum & ~((UINT64_C(1) << bit) - 1);
            if (prefix != previous) {
                oracle.push(from_bits(prefix));
                previous = prefix;
            }
        }
        oracle.drain();
#ifdef SCIPY_EXPECT_ADAPTIVE_FALLBACK
        require(adversarial.experimental_binary_mode(),
                "adversary did not exercise adaptive fallback");
#endif
        total += oracle.extractions();
        ++runs;
    }
#ifdef SCIPY_EXPECT_EARLY_FALLBACK
    // Count actual pops, but defer allocating migration to the next top().
    Heap narrow;
    {
        Oracle oracle(narrow);
        oracle.push(0.0);
        for (int i = 0; i < 256; ++i) {
            const auto distance = oracle.pop();
            oracle.push(distance + 0.5);
            require(!narrow.experimental_binary_mode(),
                    "narrow fallback happened before the next top");
        }
        oracle.pop();
        require(narrow.experimental_binary_mode(), "narrow fallback not reached");
        require(narrow.experimental_narrow_extractions() == 256,
                "narrow counter did not count actual radix pops");
        require(narrow.experimental_work_credit() > 0,
                "narrow test accidentally exhausted the work budget");
        oracle.drain();
        total += oracle.extractions();
        ++runs;
    }
#ifdef SCIPY_EXPECT_BINARY_ROW_BYPASS
    {
        auto& native = narrow.binary_heap();
        require(narrow.binary_mode(), "public binary-mode accessor is false");
        require(native.empty() && narrow.empty(), "direct row starts nonempty");
        native.push({-2.0, 0});
        require(narrow.size() == 1 && !narrow.empty(), "borrowed size is stale");
        native.push({-1.0, 1});
        require(narrow.size() == 2 && narrow.top().first == -1.0,
                "borrowed minimum or size is stale");
        native.pop();
        require(narrow.size() == 1 && narrow.top().first == -2.0,
                "borrowed pop is not visible");
        narrow.pop();
        require(native.empty() && narrow.empty(), "wrapper pop did not drain native heap");
        native.push({0.0, 2});
        require(narrow.size() == 1, "borrowed next source has stale size");
        native.pop();
        require(narrow.empty(), "borrowed next source did not drain");
        total += 3;
        ++runs;
    }
#endif
    {
        Oracle oracle(narrow);
        oracle.push(0.0);
        oracle.push(1.0);
        require(narrow.experimental_binary_mode(), "narrow fallback did not persist");
        oracle.drain();
        total += oracle.extractions();
        ++runs;
    }
    // The second nearly intact redistribution must switch before credit runs out.
    Heap poor;
    {
        Oracle oracle(poor);
        oracle.push(0.0);
        for (unsigned int i = 0; i < 4096; ++i) {
            oracle.push(std::numeric_limits<double>::max());
        }
        const std::uint64_t maximum = UINT64_C(0x7fefffffffffffff);
        std::uint64_t previous = 0;
        for (int bit = 62; bit > 0; --bit) {
            const auto prefix = maximum & ~((UINT64_C(1) << bit) - 1);
            if (prefix != previous) {
                oracle.push(from_bits(prefix));
                previous = prefix;
            }
        }
        oracle.pop();
        oracle.pop();
        require(!poor.experimental_binary_mode(), "one poor split switched too soon");
        require(poor.experimental_poor_rebases() == 1, "first poor split not counted");
        oracle.pop();
        require(poor.experimental_binary_mode(), "poor-split fallback not reached");
        require(poor.experimental_poor_rebases() == 2, "second poor split not counted");
        require(poor.experimental_work_credit() > 0,
                "poor-split test accidentally exhausted the work budget");
        oracle.drain();
        total += oracle.extractions();
        ++runs;
    }
    {
        Oracle oracle(poor);
        oracle.push(0.0);
        require(poor.experimental_binary_mode(), "poor-split fallback did not persist");
        oracle.drain();
        total += oracle.extractions();
        ++runs;
    }
    // Equal-key groups reach bucket zero and must not count as poor splits.
    {
        Heap equal;
        Oracle oracle(equal);
        oracle.push(0.0);
        for (int i = 0; i < 4096; ++i) {
            oracle.push(1.0);
            oracle.push(2.0);
        }
        oracle.drain();
        require(!equal.experimental_binary_mode(), "equal-key buckets triggered fallback");
        require(equal.experimental_poor_rebases() == 0, "bucket zero counted as poor");
        total += oracle.extractions();
        ++runs;
    }
    // Remember an earlier wide frontier even if it becomes narrow again.
    {
        Heap growing;
        Oracle oracle(growing);
        oracle.push(0.0);
        for (int i = 0; i < 128; ++i) {
            oracle.push(oracle.pop() + 0.5);
        }
        for (int i = 0; i < 8; ++i) {
            oracle.push(64.0 + (i+1)*0.25);
        }
        while (oracle.insertions() < 1024) {
            oracle.push(oracle.pop() + 0.5);
        }
        oracle.drain();
        require(!growing.experimental_binary_mode(), "earlier broad frontier was forgotten");
        require(growing.experimental_narrow_extractions() == 128,
                "narrow counter advanced after the frontier grew");
        total += oracle.extractions();
        ++runs;
    }
#endif
    std::cout << "{\"status\":\"passed\",\"extractions\":" << total
              << ",\"reused_queue_runs\":" << runs << "}" << std::endl;
}
