from dataclasses import dataclass, field, replace
from pathlib import Path
import yaml

# "float", "int", "bool" or "enum"
DType = str


@dataclass(frozen=True)
class Parameter:
    name: str
    dtype: DType
    unit: str = ""
    default: object = None
    minimum: float = None
    maximum: float = None
    choices: tuple = None
    description: str = ""
    tolerance: float = 1e-6
    observable: bool = True
    label: str = ""
    symbol: str = ""
    # a dict isn't hashable, so keep it out of eq and hash
    choice_labels: dict = field(default=None, hash=False, compare=False)

    def choice_name(self, value):
        """Name to show for a value, for enums the label if there is one"""
        s = str(value)
        if self.dtype != "enum":
            return s
        name = self.choice_labels.get(s) if self.choice_labels else None
        if not name:
            name = s.replace("_", " ")
        return name[:1].upper() + name[1:]

    def cast(self, value):
        if self.dtype == "float":
            return float(value)
        if self.dtype == "int":
            return int(value)
        if self.dtype == "enum":
            choice = str(value)
            if self.choices is not None and choice not in self.choices:
                raise ValueError("%r isn't one of the %s choices %r" % (choice, self.name, self.choices))
            return choice
        if self.dtype == "bool":
            s = str(value).strip().lower()
            if s in ("false", "0", "no", "0.0"):
                return False
            if s in ("true", "1", "yes", "1.0"):
                return True
            raise ValueError("%s wants true/false, got %r" % (self.name, value))
        raise ValueError("%s: unknown dtype %r" % (self.name, self.dtype))

    def within_bounds(self, value):
        if self.dtype not in ("float", "int"):
            return True
        # careful: both tests are False for NaN, which then counts as in bounds
        below_min = self.minimum is not None and float(value) < self.minimum
        above_max = self.maximum is not None and float(value) > self.maximum
        return not (below_min or above_max)


@dataclass(frozen=True)
class ParameterSchema:
    parameters: tuple
    # per scenario: which inputs, their defaults and bounds
    scenarios: dict = field(default=None, hash=False, compare=False)

    def __post_init__(self):
        names = self.names()
        if len(set(names)) < len(names):
            dups = {n for n in names if names.count(n) > 1}
            raise ValueError("schema lists these twice: %s" % (dups,))

    def names(self):
        return [p.name for p in self.parameters]

    def get(self, name):
        for p in self.parameters:
            if p.name == name:
                return p
        raise KeyError(name)

    def defaults(self):
        """Default of every parameter that has one"""
        return {p.name: p.default for p in self.parameters if p.default is not None}

    def cast_all(self, values):
        return {name: self.get(name).cast(value) for name, value in values.items()}

    def with_choice_labels(self, labels):
        new_params = []
        for p in self.parameters:
            # labels already on the parameter win
            if not p.choice_labels and labels.get(p.name) is not None:
                p = replace(p, choice_labels=dict(labels[p.name]))
            new_params.append(p)
        return replace(self, parameters=tuple(new_params))

    def for_scenario(self, scenario):
        scen = self.scenarios.get(scenario) if self.scenarios else None
        if scen is None:
            return self
        scen_defaults = scen.get("defaults") or {}
        scen_bounds = scen.get("bounds") or {}
        new_params = []
        for name in scen["inputs"]:  # just these, in this order
            p = self.get(name)
            if name in scen_bounds:
                minimum, maximum = scen_bounds[name]
            else:
                minimum, maximum = p.minimum, p.maximum
            new_params.append(replace(p, default=scen_defaults.get(name, p.default),
                                      minimum=minimum, maximum=maximum))
        return ParameterSchema(tuple(new_params))

    @classmethod
    def from_yaml(cls, filename):
        doc = yaml.safe_load(Path(filename).read_text(encoding="utf-8"))
        params = tuple(Parameter(**pdict) for pdict in doc["parameters"])
        return cls(params, scenarios=doc.get("scenarios"))
