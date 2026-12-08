from dataclasses import dataclass, field


class ValidationError(ValueError):
    pass


@dataclass
class ValidationReport:
    ok: bool
    errors: list = field(default_factory=list)

    def raise_if_bad(self):
        if not self.ok:
            raise ValidationError("; ".join(self.errors))


def validate_bounds(schema, values):
    errors = []
    for name, value in values.items():
        spec = schema.get(name)
        try:
            value = spec.cast(value)
        except (ValueError, TypeError):
            continue  # caught later, by validate_schema
        if not spec.within_bounds(value):
            errors.append("%s=%s outside [%s, %s] %s"
                          % (name, value, spec.minimum, spec.maximum, spec.unit))
    return ValidationReport(not errors, errors)


def validate_runtime(schema, requested, observations):
    # did the simulator actually take the values we asked for?
    errors = []
    for name, request in requested.items():
        param = schema.get(name)
        if not param.observable:
            continue
        obs = observations.get(name)
        if obs is None:
            errors.append("%s: not reported by the simulator" % name)
        elif param.dtype in ("float", "int"):
            try:
                diff = abs(float(obs) - float(request))
            except (TypeError, ValueError):
                errors.append("%s: non-numeric observation %r" % (name, obs))
                continue
            if diff > param.tolerance:
                errors.append("%s: requested %s, observed %s (tol %s)"
                              % (name, request, obs, param.tolerance))
        elif obs != request:
            errors.append("%s: requested %r, observed %r" % (name, request, obs))
    return ValidationReport(not errors, errors)


def validate_schema(schema, values):
    all_params = set(schema.names())
    errors = ["Unknown parameter %r" % (key,) for key in values if key not in all_params]
    for key, value in values.items():
        if key not in all_params:
            continue
        try:
            schema.get(key).cast(value)
        except (ValueError, TypeError) as e:
            errors.append("%s: %s" % (key, e))
    return ValidationReport(not errors, errors)
