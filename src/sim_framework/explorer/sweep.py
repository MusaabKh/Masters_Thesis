from dataclasses import dataclass, field

from .what_if import ParameterDelta


@dataclass(frozen=True)
class SweepAxis:
    name: str
    values: list

@dataclass
class ParameterGrid:
    axes: list = field(default_factory=list)

    def __post_init__(self):
        if not self.axes:
            raise ValueError("empty grid, give it an axis")
        if len(self.axes) > 2:
            raise ValueError("max 2 axes (1-D or 2-D), a heatmap can't show more")
        names = [a.name for a in self.axes]
        if len(set(names)) != len(names):
            raise ValueError("same axis twice: %s" % (names,))

    def shape(self):
        return tuple(len(a.values) for a in self.axes)

    def outer_axis(self, cost):
        if len(self.axes) == 1:
            return 0
        c1, c2 = cost(self.axes[0].name), cost(self.axes[1].name)
        n1, n2 = len(self.axes[0].values), len(self.axes[1].values)
        # the outer axis switches n-1 times, the inner one n-1 times for every outer value
        return 1 if c2 * (n2 - 1) + c1 * n2 * (n1 - 1) < c1 * (n1 - 1) + c2 * n1 * (n2 - 1) else 0

    def to_deltas(self, outer=0):
        if len(self.axes) == 1:
            combos = [(v,) for v in self.axes[0].values]
        else:
            combos = []
            for i, outer_val in enumerate(self.axes[outer].values):
                inner_vals = list(self.axes[1 - outer].values)
                if i % 2:  # snake back so only one value changes between runs
                    inner_vals.reverse()
                combos += [(outer_val, iv) if outer == 0 else (iv, outer_val) for iv in inner_vals]
        return [ParameterDelta("|".join("%s=%s" % (a.name, v) for a, v in zip(self.axes, combo)),
                               {a.name: v for a, v in zip(self.axes, combo)}, "absolute")
                for combo in combos]
