import Std

namespace Pollenomics.SharedCalibration

/-- Equal shared covariance cancels from a difference variance.  These
integers represent common exact units; the stochastic assumptions connecting
them to covariance are external to this algebraic statement. -/
theorem equal_shared_error_cancels (a b shared : Int) :
    (a + shared) + (b + shared) - 2 * shared = a + b := by
  omega

end Pollenomics.SharedCalibration
