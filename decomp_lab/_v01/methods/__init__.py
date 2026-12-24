"""构建方法注册表。每个模块独立声明其流程、专属指令与适配说明。"""

from . import decomp, direct, least_to_most, mot, plan_and_solve

METHODS = {
    method.id: method
    for method in (
        direct.METHOD,
        plan_and_solve.METHOD,
        mot.METHOD,
        least_to_most.METHOD,
        decomp.METHOD,
    )
}
