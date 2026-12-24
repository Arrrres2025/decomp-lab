# Code as Policies · Hierarchical · 全部请求

qwen4 · 真实请求回执

入口先实现，解析未定义调用后递归补齐函数，按名称绑定原始实现。

保留分层代码生成的未定义调用发现、递归补齐与名称绑定。去掉示范、机器人环境、重试和修复。通过静态语法与作用域分析取代构建期运行。文本使用显式未绑定调用的声明式图，属于跨域变体。

## 标签去重与排序 · 重复 1

trimmed_exact_v1 · 2 / 3 通过 · fail

### 构建 1 · 实现当前节点并发现新调用 · main

请求 SHA-256　88a651968fd45738b7dc5b0106348b91d792af9baf0630ef64f5d375c104d855

求解职责（公共）　·　文本模块接口（公共）　·　模块分工（专属）　·　任务适配（公共）　·　接口约束（专属）　·　展开规则（专属）　·　工作草稿与提交分界（公共）　·　命名调用表示（专属）　·　交付要求（公共）

**可见信息与调用预算**

```json
{
  "node": "main",
  "scope": {
    "full_task": true,
    "origin": "public",
    "interfaces": [],
    "history": 0
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 804,
    "context_window": 32768,
    "requested": 4096,
    "effective": 4096,
    "margin": 8
  },
  "sent": true
}
```

**system**

```text
[Role]
You are responsible for developing a reusable solution
to a given task.

[Input]
You will receive:
- A description of the task.
- A description of its inputs.
- A description of the expected outputs.

[Objective]
Following the task-specific requirements below,
develop a reusable solution that satisfies the
given task description and can be applied to
different valid inputs.

The solution will be used later when actual inputs
are provided.

[Module Interface]
At run time a module with no dependencies receives the original input as
plain text. A module with dependencies receives the original text under
[original_input] followed by each direct dependency's result under its
name in square brackets. The final answer is the entry module's output.

[Method]
Write the current implementation first. For separable operations use
calls to descriptive, as-yet undefined helper functions. A separate
generator will implement those functions recursively from their call
interfaces. Complete an indivisible operation directly. Do not provide
helper bodies in this reply.

[Task-Specific Requirements]
Write a system prompt for a language model that will
perform the given task.

The language model will receive your system prompt
and a new input each time it is called.

It will not have access to the task description
provided to you.

When there is one input, it will be provided as
plain text.

When there are multiple inputs, each will be labeled
with its corresponding input name in square brackets.

Write the instructions directly for the language model
that will perform the task.

The expected output requirements describe what that
language model must produce when it receives an input.

Express a helper call as a named dependency. Each helper will
receive the original text input. Your prompt will receive the helper's
result under its name. Specify the helper's behavior and output format.
Choose the calls for this module only. A leaf has no calls.

End decomposition when the implementation needs no unresolved helper calls.

[Response Format]
Use these two headings in order, starting each on a new line.
[Working Notes]
Write any working notes here. This section may be empty unless the method
requires a plan. If a plan is required, write it here before carrying it out.
[Solution]
Write the complete deliverable here, then stop. Do not add an end marker.
The output requirements below apply only to the content of this last section.

[Submission Encoding]
In the solution section return one JSON object with exactly two fields:
- prompt (string), the complete system prompt for this module.
- calls (object), mapping each directly called helper name to a string
describing its task, input and expected result. Use plain Python
identifiers as keys. For a leaf, calls is an empty object. The name
main is reserved for the entry. Do not include helper implementations.

The requirements below apply only inside the prompt field. The
submission itself must contain the JSON object with both fields.

[Output Requirements]
Return only the complete system prompt.

Do not answer a particular instance, request an input,
or provide executable code.

Do not include demonstrations, sample inputs or sample outputs
in the system prompt. Describe the procedure and the output format
in words without worked examples.
```

**user**

```text
{
  "task_description": "Read space-separated uppercase letter codes. Remove repeated codes, then order the distinct codes alphabetically.",
  "inputs": {
    "question": "One or more uppercase English letter codes separated by spaces."
  },
  "expected_output": "Return only the sorted codes joined by a single vertical bar, with no spaces."
}
```

**其余完整参数及工具**

```json
{
  "model": "qwen4",
  "reasoning_effort": "none",
  "temperature": 0.0,
  "top_p": 1.0,
  "n": 1,
  "stream": false,
  "max_tokens": 4096
}
```

**原始响应**

```json
{
  "id": "chatcmpl-ef3f271094a84ff19ac6f08b",
  "object": "chat.completion",
  "created": 1798052304,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Working Notes]\nThe task is a simple string manipulation: split by spaces, deduplicate, sort alphabetically, and join with '|'. This can be accomplished in a single step by the language model without needing any helper functions. Therefore, the module is a leaf.\n\n[Solution]\n{\n  \"prompt\": \"You will receive a string containing one or more uppercase English letter codes separated by spaces. Your task is to process these codes by first removing any duplicate codes, then sorting the remaining distinct codes in alphabetical order. Finally, join the sorted codes together using a single vertical bar character ('|') as the separator, ensuring there are no spaces in the resulting string. Return only this final formatted string as your output.\",\n  \"calls\": {}\n}"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 804,
    "completion_tokens": 157,
    "total_tokens": 961,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 804,
    "prompt_ms": 127.8,
    "prompt_per_token_ms": 0.159,
    "prompt_per_second": 6291.1,
    "predicted_n": 157,
    "predicted_ms": 276.8,
    "predicted_per_token_ms": 1.763,
    "predicted_per_second": 567.2,
    "read_ms": 126.8,
    "read_per_second": 6340.7,
    "decode_windows": 55,
    "decode_window_tokens": 157,
    "draft_n": 175,
    "draft_n_accepted": 104
  }
}
```

### 绑定关系与节点实现

```json
{
  "entry": "main",
  "order": [
    "main"
  ],
  "edges": {
    "main": []
  },
  "expanded": false,
  "unused": []
}
```

```json
[
  {
    "name": "main",
    "dependencies": [],
    "references": [],
    "implementation": "You will receive a string containing one or more uppercase English letter codes separated by spaces. Your task is to process these codes by first removing any duplicate codes, then sorting the remaining distinct codes in alphabetical order. Finally, join the sorted codes together using a single vertical bar character ('|') as the separator, ensuring there are no spaces in the resulting string. Return only this final formatted string as your output.",
    "sha256": "c646e369d08284d8f47f7cb1b7c9aca4d1f91e4ed10dfc947dca2f2f32d0b666",
    "call_index": 0,
    "format_mode": "raw",
    "strict_format": true
  }
]
```

### 封存产物

```text
{"entry":"main","nodes":[{"dependencies":[],"name":"main","prompt":"You will receive a string containing one or more uppercase English letter codes separated by spaces. Your task is to process these codes by first removing any duplicate codes, then sorting the remaining distinct codes in alphabetical order. Finally, join the sorted codes together using a single vertical bar character ('|') as the separator, ensuring there are no spaces in the resulting string. Return only this final formatted string as your output."}],"version":1}
```

### 执行 1 · 冻结后答题 · 输入 1 · main

请求 SHA-256　1abb0e8b41947cfb93144562ab708286c3729f097b84a91490ef75b795590502

封存提示词（专属）

**可见信息与调用预算**

```json
{
  "node": "main",
  "scope": {
    "full_task": false,
    "origin": "封存节点与当前运行输入"
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 114,
    "context_window": 32768,
    "requested": 4096,
    "effective": 4096,
    "margin": 8
  },
  "sent": true
}
```

**system**

```text
You will receive a string containing one or more uppercase English letter codes separated by spaces. Your task is to process these codes by first removing any duplicate codes, then sorting the remaining distinct codes in alphabetical order. Finally, join the sorted codes together using a single vertical bar character ('|') as the separator, ensuring there are no spaces in the resulting string. Return only this final formatted string as your output.
```

**user**

```text
TEAL RED RED BLUE
```

**其余完整参数及工具**

```json
{
  "model": "qwen4",
  "reasoning_effort": "none",
  "temperature": 0.0,
  "top_p": 1.0,
  "n": 1,
  "stream": false,
  "max_tokens": 4096
}
```

**原始响应**

```json
{
  "id": "chatcmpl-f78893a4d1a04802bca5d919",
  "object": "chat.completion",
  "created": 1798052343,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "BLUE|RED|TEAL"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 114,
    "completion_tokens": 7,
    "total_tokens": 121,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 114,
    "prompt_ms": 60.4,
    "prompt_per_token_ms": 0.53,
    "prompt_per_second": 1887.4,
    "predicted_n": 7,
    "predicted_ms": 23.4,
    "predicted_per_token_ms": 3.343,
    "predicted_per_second": 299.1,
    "read_ms": 60.1,
    "read_per_second": 1896.8,
    "decode_windows": 4,
    "decode_window_tokens": 7,
    "draft_n": 16,
    "draft_n_accepted": 5
  }
}
```

### 执行 2 · 冻结后答题 · 输入 2 · main

请求 SHA-256　08e8b53ff6d488320aa409b04d7314d907a438e0369a2b72c6d7089a918a5247

封存提示词（专属）

**可见信息与调用预算**

```json
{
  "node": "main",
  "scope": {
    "full_task": false,
    "origin": "封存节点与当前运行输入"
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 114,
    "context_window": 32768,
    "requested": 4096,
    "effective": 4096,
    "margin": 8
  },
  "sent": true
}
```

**system**

```text
You will receive a string containing one or more uppercase English letter codes separated by spaces. Your task is to process these codes by first removing any duplicate codes, then sorting the remaining distinct codes in alphabetical order. Finally, join the sorted codes together using a single vertical bar character ('|') as the separator, ensuring there are no spaces in the resulting string. Return only this final formatted string as your output.
```

**user**

```text
ZZ A AA ZZ A
```

**其余完整参数及工具**

```json
{
  "model": "qwen4",
  "reasoning_effort": "none",
  "temperature": 0.0,
  "top_p": 1.0,
  "n": 1,
  "stream": false,
  "max_tokens": 4096
}
```

**原始响应**

```json
{
  "id": "chatcmpl-3917a5cb05eb484595a55f64",
  "object": "chat.completion",
  "created": 1798052345,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "AA|ZZ"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 114,
    "completion_tokens": 4,
    "total_tokens": 118,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 114,
    "prompt_ms": 64.3,
    "prompt_per_token_ms": 0.564,
    "prompt_per_second": 1772.9,
    "predicted_n": 4,
    "predicted_ms": 12.1,
    "predicted_per_token_ms": 3.025,
    "predicted_per_second": 330.6,
    "read_ms": 64.0,
    "read_per_second": 1781.2,
    "decode_windows": 2,
    "decode_window_tokens": 4,
    "draft_n": 2,
    "draft_n_accepted": 2
  }
}
```

### 执行 3 · 冻结后答题 · 输入 3 · main

请求 SHA-256　76e3b78c08edde8f2e97b70d3bed95f9639ed4ead49f25e9690bd75fedc8070a

封存提示词（专属）

**可见信息与调用预算**

```json
{
  "node": "main",
  "scope": {
    "full_task": false,
    "origin": "封存节点与当前运行输入"
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 112,
    "context_window": 32768,
    "requested": 4096,
    "effective": 4096,
    "margin": 8
  },
  "sent": true
}
```

**system**

```text
You will receive a string containing one or more uppercase English letter codes separated by spaces. Your task is to process these codes by first removing any duplicate codes, then sorting the remaining distinct codes in alphabetical order. Finally, join the sorted codes together using a single vertical bar character ('|') as the separator, ensuring there are no spaces in the resulting string. Return only this final formatted string as your output.
```

**user**

```text
K K K
```

**其余完整参数及工具**

```json
{
  "model": "qwen4",
  "reasoning_effort": "none",
  "temperature": 0.0,
  "top_p": 1.0,
  "n": 1,
  "stream": false,
  "max_tokens": 4096
}
```

**原始响应**

```json
{
  "id": "chatcmpl-b62dd0188ff44a41aafea534",
  "object": "chat.completion",
  "created": 1798052348,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "K"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 112,
    "completion_tokens": 2,
    "total_tokens": 114,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 112,
    "prompt_ms": 63.1,
    "prompt_per_token_ms": 0.563,
    "prompt_per_second": 1775.0,
    "predicted_n": 2,
    "predicted_ms": 22.3,
    "predicted_per_token_ms": 11.15,
    "predicted_per_second": 89.7,
    "read_ms": 62.6,
    "read_per_second": 1789.1,
    "decode_windows": 2,
    "decode_window_tokens": 2,
    "draft_n": 4,
    "draft_n_accepted": 0
  }
}
```

## 整数序列的跨度 · 重复 1

typed_v2 · 5 / 5 通过 · pass

### 构建 1 · 实现当前节点并发现新调用 · span

请求 SHA-256　ac85efef6146d9f02b22bbb641a82467e75b112a629be0d22a45cd9fde217b62

求解职责（公共）　·　模块分工（专属）　·　任务适配（公共）　·　函数模块接口（公共）　·　接口约束（专属）　·　展开规则（专属）　·　工作草稿与提交分界（公共）　·　交付要求（公共）

**可见信息与调用预算**

```json
{
  "node": "span",
  "scope": {
    "full_task": true,
    "origin": "public",
    "interfaces": [],
    "history": 0
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 591,
    "context_window": 32768,
    "requested": 4096,
    "effective": 4096,
    "margin": 8
  },
  "sent": true
}
```

**system**

```text
[Role]
You are responsible for developing a reusable solution
to a given task.

[Input]
You will receive:
- A description of the task.
- A description of its inputs.
- A description of the expected outputs.

[Objective]
Following the task-specific requirements below,
develop a reusable solution that satisfies the
given task description and can be applied to
different valid inputs.

The solution will be used later when actual inputs
are provided.

[Method]
Write the current implementation first. For separable operations use
calls to descriptive, as-yet undefined helper functions. A separate
generator will implement those functions recursively from their call
interfaces. Complete an indivisible operation directly. Do not provide
helper bodies in this reply.

[Task-Specific Requirements]
Implement the given task as a Python function.

Use the exact Python function header provided in
the input, including the function name, parameters,
default values, and type annotations.

The supplied module preamble will already be available
in the final program.

Place any additional imports and private helper
functions inside the function body.

[Module Interface]
A dependency is an external function. Call it by name and leave its
implementation to the separate generator. Only utilities private to
this module belong inside its body. A leaf can be implemented directly.

Use direct, named calls. Make the argument expressions and
assignment targets informative. A short comment immediately before
a helper call can describe its contract. Built-ins and imported functions
are already available. When given call sites instead of a def header,
define the named helper with parameters compatible with those calls.

End decomposition when the implementation needs no unresolved helper calls.

[Response Format]
Use these two headings in order, starting each on a new line.
[Working Notes]
Write any working notes here. This section may be empty unless the method
requires a plan. If a plan is required, write it here before carrying it out.
[Solution]
Write the complete deliverable here, then stop. Do not add an end marker.
The output requirements below apply only to the content of this last section.

[Output Requirements]
Return only one complete Python function definition,
starting with the supplied def header.

Do not include the module preamble, test cases,
Markdown formatting, or explanatory text.
```

**user**

```text
{
  "task_description": "Return the range of a nonempty list of integers. The range is the maximum minus the minimum. Do not change the list.",
  "function_header": "def span(values):",
  "expected_output": "Return the range as an integer.",
  "module_preamble": ""
}
```

**其余完整参数及工具**

```json
{
  "model": "qwen4",
  "reasoning_effort": "none",
  "temperature": 0.0,
  "top_p": 1.0,
  "n": 1,
  "stream": false,
  "max_tokens": 4096
}
```

**原始响应**

```json
{
  "id": "chatcmpl-528d10b9f3744df4b7157774",
  "object": "chat.completion",
  "created": 1798052317,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Working Notes]\nThe task requires computing the range (max - min) of a nonempty list of integers without modifying the list. This is a straightforward operation that can be implemented directly using built-in `max()` and `min()` functions. No helper functions are needed.\n\n[Solution]\ndef span(values):\n    return max(values) - min(values)"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 591,
    "completion_tokens": 76,
    "total_tokens": 667,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 591,
    "prompt_ms": 119.2,
    "prompt_per_token_ms": 0.202,
    "prompt_per_second": 4958.1,
    "predicted_n": 76,
    "predicted_ms": 120.3,
    "predicted_per_token_ms": 1.583,
    "predicted_per_second": 631.8,
    "read_ms": 118.9,
    "read_per_second": 4970.6,
    "decode_windows": 19,
    "decode_window_tokens": 76,
    "draft_n": 73,
    "draft_n_accepted": 59
  }
}
```

### 绑定关系与节点实现

```json
{
  "entry": "span",
  "order": [
    "span"
  ],
  "edges": {
    "span": []
  },
  "expanded": false,
  "unused": []
}
```

```json
[
  {
    "name": "span",
    "dependencies": [],
    "references": [],
    "implementation": "def span(values):\n    return max(values) - min(values)",
    "sha256": "2912a6146ee112f239686ae6edf9d7a59030b417b5af94fd616fcad1916d0bb1",
    "call_index": 0,
    "format_mode": "raw",
    "strict_format": true
  }
]
```

### 封存产物

```text
def span(values):
    return max(values) - min(values)
```

## 最长连续达标天数 · 重复 1

typed_v2 · 6 / 6 通过 · pass

### 构建 1 · 实现当前节点并发现新调用 · longest_streak

请求 SHA-256　0349dab0d7b469475d7073507a32669a31bc76e839592a39ec5fc47ebf81b974

求解职责（公共）　·　模块分工（专属）　·　任务适配（公共）　·　函数模块接口（公共）　·　接口约束（专属）　·　展开规则（专属）　·　工作草稿与提交分界（公共）　·　交付要求（公共）

**可见信息与调用预算**

```json
{
  "node": "longest_streak",
  "scope": {
    "full_task": true,
    "origin": "public",
    "interfaces": [],
    "history": 0
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 619,
    "context_window": 32768,
    "requested": 4096,
    "effective": 4096,
    "margin": 8
  },
  "sent": true
}
```

**system**

```text
[Role]
You are responsible for developing a reusable solution
to a given task.

[Input]
You will receive:
- A description of the task.
- A description of its inputs.
- A description of the expected outputs.

[Objective]
Following the task-specific requirements below,
develop a reusable solution that satisfies the
given task description and can be applied to
different valid inputs.

The solution will be used later when actual inputs
are provided.

[Method]
Write the current implementation first. For separable operations use
calls to descriptive, as-yet undefined helper functions. A separate
generator will implement those functions recursively from their call
interfaces. Complete an indivisible operation directly. Do not provide
helper bodies in this reply.

[Task-Specific Requirements]
Implement the given task as a Python function.

Use the exact Python function header provided in
the input, including the function name, parameters,
default values, and type annotations.

The supplied module preamble will already be available
in the final program.

Place any additional imports and private helper
functions inside the function body.

[Module Interface]
A dependency is an external function. Call it by name and leave its
implementation to the separate generator. Only utilities private to
this module belong inside its body. A leaf can be implemented directly.

Use direct, named calls. Make the argument expressions and
assignment targets informative. A short comment immediately before
a helper call can describe its contract. Built-ins and imported functions
are already available. When given call sites instead of a def header,
define the named helper with parameters compatible with those calls.

End decomposition when the implementation needs no unresolved helper calls.

[Response Format]
Use these two headings in order, starting each on a new line.
[Working Notes]
Write any working notes here. This section may be empty unless the method
requires a plan. If a plan is required, write it here before carrying it out.
[Solution]
Write the complete deliverable here, then stop. Do not add an end marker.
The output requirements below apply only to the content of this last section.

[Output Requirements]
Return only one complete Python function definition,
starting with the supplied def header.

Do not include the module preamble, test cases,
Markdown formatting, or explanatory text.
```

**user**

```text
{
  "task_description": "Daily readings are listed in time order. Find the longest consecutive run of days with a reading at least the given threshold. A missing reading (None) breaks a run. The list may be empty.",
  "function_header": "def longest_streak(readings, threshold):",
  "expected_output": "Return the run length as an integer. Return 0 if no day qualifies.",
  "module_preamble": ""
}
```

**其余完整参数及工具**

```json
{
  "model": "qwen4",
  "reasoning_effort": "none",
  "temperature": 0.0,
  "top_p": 1.0,
  "n": 1,
  "stream": false,
  "max_tokens": 4096
}
```

**原始响应**

```json
{
  "id": "chatcmpl-532dec74b4844e58be34367e",
  "object": "chat.completion",
  "created": 1798052325,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Working Notes]\nThe task requires finding the longest consecutive run of readings that are at least a given threshold. None values break runs. The list may be empty. This is a straightforward single-pass algorithm: iterate through the list, track current streak and max streak, reset on None or below-threshold values. No helper functions are needed — this can be implemented directly as a leaf function.\n\n[Solution]\ndef longest_streak(readings, threshold):\n    max_streak = 0\n    current_streak = 0\n    for reading in readings:\n        if reading is not None and reading >= threshold:\n            current_streak += 1\n            if current_streak > max_streak:\n                max_streak = current_streak\n        else:\n            current_streak = 0\n    return max_streak"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 619,
    "completion_tokens": 175,
    "total_tokens": 794,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 619,
    "prompt_ms": 106.0,
    "prompt_per_token_ms": 0.171,
    "prompt_per_second": 5839.6,
    "predicted_n": 175,
    "predicted_ms": 231.3,
    "predicted_per_token_ms": 1.322,
    "predicted_per_second": 756.6,
    "read_ms": 104.8,
    "read_per_second": 5906.5,
    "decode_windows": 46,
    "decode_window_tokens": 175,
    "draft_n": 171,
    "draft_n_accepted": 129
  }
}
```

### 绑定关系与节点实现

```json
{
  "entry": "longest_streak",
  "order": [
    "longest_streak"
  ],
  "edges": {
    "longest_streak": []
  },
  "expanded": false,
  "unused": []
}
```

```json
[
  {
    "name": "longest_streak",
    "dependencies": [],
    "references": [],
    "implementation": "def longest_streak(readings, threshold):\n    max_streak = 0\n    current_streak = 0\n    for reading in readings:\n        if reading is not None and reading >= threshold:\n            current_streak += 1\n            if current_streak > max_streak:\n                max_streak = current_streak\n        else:\n            current_streak = 0\n    return max_streak",
    "sha256": "5c5de1626eba86cc1e26dbce5d48c150a9953b3593e038b4f9b9aa56db292c0f",
    "call_index": 0,
    "format_mode": "raw",
    "strict_format": true
  }
]
```

### 封存产物

```text
def longest_streak(readings, threshold):
    max_streak = 0
    current_streak = 0
    for reading in readings:
        if reading is not None and reading >= threshold:
            current_streak += 1
            if current_streak > max_streak:
                max_streak = current_streak
        else:
            current_streak = 0
    return max_streak
```
