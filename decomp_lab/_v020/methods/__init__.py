"""The single registry used by construction, audit and the offline report."""

from . import code_as_policies, decomp, direct, least_to_most, mot, parsel, plan_and_solve


def registry(*modules):
    result = {}
    for module in modules:
        method = module.METHOD
        if method.id in result:
            raise ValueError(f"Duplicate method id: {method.id}")
        result[method.id] = method
    return result


METHODS = registry(direct, plan_and_solve, mot, least_to_most, decomp, parsel, code_as_policies)
