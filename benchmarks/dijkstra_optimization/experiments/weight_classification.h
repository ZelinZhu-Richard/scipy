#ifndef SCIPY_DIJKSTRA_WEIGHT_CLASSIFICATION_EXPERIMENT_H
#define SCIPY_DIJKSTRA_WEIGHT_CLASSIFICATION_EXPERIMENT_H

#include <cstddef>

namespace weight_experiment {

// Bit 0: at least one negative weight. Bit 1: at least one non-unit weight.
// IEEE comparisons deliberately retain NaN, infinity, and signed-zero behavior.
inline unsigned int classify(const char* data, std::ptrdiff_t count,
                             std::ptrdiff_t stride) noexcept {
    unsigned int flags = 0;
    if (stride == static_cast<std::ptrdiff_t>(sizeof(double))) {
        const auto* weights = reinterpret_cast<const double*>(data);
        for (std::ptrdiff_t i = 0; i < count; ++i) {
            const double value = weights[i];
            flags |= static_cast<unsigned int>(value < 0.0);
            flags |= static_cast<unsigned int>(value != 1.0) << 1;
        }
    } else {
        for (std::ptrdiff_t i = 0; i < count; ++i) {
            const double value = *reinterpret_cast<const double*>(data + i * stride);
            flags |= static_cast<unsigned int>(value < 0.0);
            flags |= static_cast<unsigned int>(value != 1.0) << 1;
        }
    }
    return flags;
}

}  // namespace weight_experiment
#endif
