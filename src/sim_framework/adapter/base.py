import abc
from dataclasses import dataclass



"""Base class for simulator adapters.
Each new simulator adapter should subclass this and implement the abstract methods."""

class SimulatorAdapter(abc.ABC):
    name = "abstract"
    version = "0.0.0"
    time_unit = None  # e.g. "s" or "steps", what step() counts in
    default_run_length: float = 0.
    default_warmup: float = 0.
    # set False by the runner in evaluation mode: no settle checks, no read-back checks
    checks = True

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    @abc.abstractmethod
    def open(self):
        pass

    @abc.abstractmethod
    def close(self):
        pass

    @abc.abstractmethod
    def scenarios(self):
        pass

    @property
    @abc.abstractmethod
    def parameter_schema(self):
        pass

    @property
    def metric_labels(self):
        return {}

    @property
    def setup_outputs(self):
        # outputs that only echo the set-up of the run, not results
        return frozenset()

    @abc.abstractmethod
    def reset(self, scenario, *, seed=None):
        pass

    @abc.abstractmethod
    def apply_parameters(self, values):
        pass

    @abc.abstractmethod
    def verify_applied(self, values):
        """Read back what the sim actually has, as {name: value}, for the parameters it can see.
        The runner checks these against each parameter's tolerance"""
        pass

    def prepare_measurement(self):
        pass

    @abc.abstractmethod
    def step(self, duration):
        pass

    @abc.abstractmethod
    def extract_outputs(self):
        pass

    def capabilities(self):
        return set()

    def baseline_outputs(self, scenario):
        return None

    def cache_context(self):
        return {}

    def run_info(self):
        return {}

    def change_cost(self, parameter):
        # in a 2D sweep the expensive one to change goes on the outer loop
        return 1.0

    def supported_actions(self):
        return []

    def interact(self, action, **params):
        raise NotImplementedError("%s does not support action %r. Supported actions: %s"
                                  % (type(self).__name__, action, self.supported_actions()))


@dataclass(frozen=True)
class ScenarioRef:
    id: str
    description: str = ""
