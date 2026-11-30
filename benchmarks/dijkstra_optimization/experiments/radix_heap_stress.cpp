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
    }
    std::cout << "{\"status\":\"passed\",\"extractions\":" << total
              << ",\"reused_queue_runs\":46}" << std::endl;
}
