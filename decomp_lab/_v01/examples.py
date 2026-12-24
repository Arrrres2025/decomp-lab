"""Invented acceptance tasks. Only public specifications are given to builders."""
from .core import Task


def examples():
    return [
        Task("codes", "标签去重与排序", "text", {
            "task_description": "Read space-separated uppercase letter codes. Remove repeated codes, "
                                "then order the distinct codes alphabetically.",
            "inputs": {"question": "One or more uppercase English letter codes separated by spaces."},
            "expected_output": "Return only the sorted codes joined by a single vertical bar, with no spaces."
        }),
        Task("span", "整数序列的跨度", "python", {
            "task_description": "Return the range of a nonempty list of integers. The range is the "
                                "maximum minus the minimum. Do not change the list.",
            "function_header": "def span(values):",
            "expected_output": "Return the range as an integer.",
            "module_preamble": ""
        }),
        Task("streak", "最长连续达标天数", "python", {
            "task_description": "Daily readings are listed in time order. Find the longest consecutive "
                                "run of days with a reading at least the given threshold. "
                                "A missing reading (None) breaks a run. The list may be empty.",
            "function_header": "def longest_streak(readings, threshold):",
            "expected_output": "Return the run length as an integer. Return 0 if no day qualifies.",
            "module_preamble": ""
        }),
    ]


def cases():
    """Only the independent acceptance step consumes these inputs and expected values."""
    def case(args, expected):
        return dict(args=args, expected=expected)
    fixtures = {
        "codes": [case(["TEAL RED RED BLUE"], "BLUE|RED|TEAL"),
                  case(["ZZ A AA ZZ A"], "A|AA|ZZ"), case(["K K K"], "K")],
        "span": [case([[3, -4, 1, 3]], 7), case([[-7]], 0), case([[-9, -2, -6]], 7),
                 case([[0, 0, 0]], 0), case([[18, 99, 2, 4]], 97)],
        "streak": [case([[], 2], 0), case([[None, 4, 3, None, 3, 6, 7], 3], 3),
                   case([[1, 1], 2], 0), case([[-1, -1, -2, 1], -1], 2),
                   case([[6, 6, 6, 1], 6], 3), case([[None, None], 0], 0)]
    }
    for item in fixtures["span"]:
        item["preserve_args"] = True
    return fixtures
