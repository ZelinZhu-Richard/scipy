# Experimental kernels; this module is not imported by SciPy.
# Compile with the same Cython and C++ settings as the shortest-path extensions.
import numpy as np
cimport cython

cdef extern from "weight_classification.h" namespace "weight_experiment" nogil:
    unsigned int classify(const char*, Py_ssize_t, Py_ssize_t) noexcept


@cython.boundscheck(False)
@cython.wraparound(False)
cdef bint _existing_is_unit_weight(const double[:] weights) noexcept nogil:
    cdef Py_ssize_t i
    for i in range(weights.shape[0]):
        if weights[i] != 1:
            return False
    return True


@cython.boundscheck(False)
@cython.wraparound(False)
cdef unsigned int _classify_cython(const double[:] weights) noexcept nogil:
    cdef:
        Py_ssize_t i
        unsigned int flags = 0
        double value
    for i in range(weights.shape[0]):
        value = weights[i]
        flags |= value < 0
        flags |= (value != 1) << 1
    return flags


def existing(weights, bint check_unit=True):
    """Current two-stage policy after float64 graph validation."""
    cdef bint negative = np.any(weights < 0)
    cdef unsigned int flags = negative
    if check_unit:
        flags |= (not _existing_is_unit_weight(weights)) << 1
    else:
        # The unit bit is deliberately ignored for bounded weighted queries.
        flags |= 2
    return flags


def combined_cython(const double[:] weights, bint check_unit=True):
    """One pass, no NumPy comparison temporary; honors arbitrary strides."""
    cdef unsigned int flags
    with nogil:
        flags = _classify_cython(weights)
    return flags if check_unit else flags | 2


@cython.boundscheck(False)
@cython.wraparound(False)
def combined_cpp(const double[:] weights, bint check_unit=True):
    """C++ contiguous specialization plus a byte-strided fallback."""
    cdef:
        unsigned int flags
        const char* data = NULL
    if weights.shape[0]:
        data = <const char*>&weights[0]
    with nogil:
        flags = classify(data, weights.shape[0], weights.strides[0])
    return flags if check_unit else flags | 2
