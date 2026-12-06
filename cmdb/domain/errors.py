"""可向客户端返回的业务错误。"""


class Problem(ValueError):
    """输入或业务约束不满足。"""


class Conflict(Problem):
    """客户端版本已过期，需要重新读取数据。"""
