# Sample App

A tiny order/pricing/inventory package used by the AgentOptimizer
benchmark workload.

## Usage

```python
from sample_app.pricing import calc_total

total = calc_total(10.0, 3, discount=0.1)
print(total)  # 27.0
```

Note: the function in the example above is wrong (DEV-04): the
actual function is `calculate_total`, and the example output is
wrong for the current (buggy) implementation.
