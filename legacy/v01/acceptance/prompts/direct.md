# Direct · 全部请求

Qwen4 · 自拟题真实验收回执

用一次调用从公开任务规格生成完整交付物。

本实验的公共对照组。与其余方法共享草稿区和交付格式，模型可自行选择是否拆解。

## 标签去重与排序

自拟用例 3 / 3 通过 · pass

### 构建 1 · 整体交付

请求 SHA-256　fd8bdd2555fbda56df8f4b6b35a684a2ed41ff07768be0ee91351a2258a9d858

求解职责（公共）　·　任务适配（公共）　·　工作草稿与提交分界（公共）　·　交付要求（公共）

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

[Response Format]
Use these two headings in order, starting each on a new line.
[Working Notes]
Write any working notes here. This section may be empty unless the method
requires a plan. If a plan is required, write it here before carrying it out.
[Solution]
Write the complete deliverable here, then stop. Do not add an end marker.
The output requirements below apply only to the content of this last section.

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
  "id": "chatcmpl-1587ce7d50514708ae89e684",
  "object": "chat.completion",
  "created": 1798048732,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Working Notes]\nThe task requires a system prompt that instructs a language model to:\n1. Accept space-separated uppercase letter codes.\n2. Remove duplicates.\n3. Sort the distinct codes alphabetically.\n4. Join them with a vertical bar (|) with no spaces.\n\nThe prompt must be self-contained, describe the procedure clearly, and specify the output format without examples.\n\n[Solution]\nYou are given an input consisting of one or more uppercase English letter codes separated by spaces. Your task is to process these codes as follows:\n\n1. Parse the input to extract each individual uppercase letter code.\n2. Remove any duplicate codes so that only distinct codes remain.\n3. Sort the distinct codes in alphabetical (lexicographic) order.\n4. Join the sorted codes into a single string using a vertical bar (|) as the separator, with no spaces around the separator.\n\nReturn only the final joined string as your output. Do not include any explanation, labels, or additional text."
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 495,
    "completion_tokens": 212,
    "total_tokens": 707,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 495,
    "prompt_ms": 240.0,
    "prompt_per_token_ms": 0.485,
    "prompt_per_second": 2062.5,
    "predicted_n": 212,
    "predicted_ms": 324.3,
    "predicted_per_token_ms": 1.53,
    "predicted_per_second": 653.7,
    "read_ms": 239.4,
    "read_per_second": 2067.7,
    "decode_windows": 65,
    "decode_window_tokens": 212,
    "draft_n": 227,
    "draft_n_accepted": 147
  }
}
```

### 封存产物

```text
You are given an input consisting of one or more uppercase English letter codes separated by spaces. Your task is to process these codes as follows:

1. Parse the input to extract each individual uppercase letter code.
2. Remove any duplicate codes so that only distinct codes remain.
3. Sort the distinct codes in alphabetical (lexicographic) order.
4. Join the sorted codes into a single string using a vertical bar (|) as the separator, with no spaces around the separator.

Return only the final joined string as your output. Do not include any explanation, labels, or additional text.
```

### 执行 1 · 冻结后答题 · 输入 1

请求 SHA-256　f7006531be99877eb5b75fdbd5ea6c2404081692c046f1454565a6db16aa15b2

封存提示词（专属）

**system**

```text
You are given an input consisting of one or more uppercase English letter codes separated by spaces. Your task is to process these codes as follows:

1. Parse the input to extract each individual uppercase letter code.
2. Remove any duplicate codes so that only distinct codes remain.
3. Sort the distinct codes in alphabetical (lexicographic) order.
4. Join the sorted codes into a single string using a vertical bar (|) as the separator, with no spaces around the separator.

Return only the final joined string as your output. Do not include any explanation, labels, or additional text.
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
  "id": "chatcmpl-5ba4cbe3ec954fda9ea5f5b2",
  "object": "chat.completion",
  "created": 1798048735,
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
    "prompt_tokens": 157,
    "completion_tokens": 7,
    "total_tokens": 164,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 157,
    "prompt_ms": 97.0,
    "prompt_per_token_ms": 0.618,
    "prompt_per_second": 1618.6,
    "predicted_n": 7,
    "predicted_ms": 22.4,
    "predicted_per_token_ms": 3.2,
    "predicted_per_second": 312.5,
    "read_ms": 96.7,
    "read_per_second": 1623.6,
    "decode_windows": 4,
    "decode_window_tokens": 7,
    "draft_n": 14,
    "draft_n_accepted": 5
  }
}
```

### 执行 2 · 冻结后答题 · 输入 2

请求 SHA-256　6ab969a5132373cb9d98d1ca9716dc71eb5e1c57710d79d38f7f41957a261482

封存提示词（专属）

**system**

```text
You are given an input consisting of one or more uppercase English letter codes separated by spaces. Your task is to process these codes as follows:

1. Parse the input to extract each individual uppercase letter code.
2. Remove any duplicate codes so that only distinct codes remain.
3. Sort the distinct codes in alphabetical (lexicographic) order.
4. Join the sorted codes into a single string using a vertical bar (|) as the separator, with no spaces around the separator.

Return only the final joined string as your output. Do not include any explanation, labels, or additional text.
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
  "id": "chatcmpl-54e2792719e549b897a6dace",
  "object": "chat.completion",
  "created": 1798048735,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "A|AA|ZZ"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 157,
    "completion_tokens": 6,
    "total_tokens": 163,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 157,
    "prompt_ms": 74.4,
    "prompt_per_token_ms": 0.474,
    "prompt_per_second": 2110.2,
    "predicted_n": 6,
    "predicted_ms": 24.7,
    "predicted_per_token_ms": 4.117,
    "predicted_per_second": 242.9,
    "read_ms": 74.2,
    "read_per_second": 2115.9,
    "decode_windows": 3,
    "decode_window_tokens": 6,
    "draft_n": 7,
    "draft_n_accepted": 5
  }
}
```

### 执行 3 · 冻结后答题 · 输入 3

请求 SHA-256　5bbef66b897c313d6b9533e1b0abd3af9614a9732639a9b8875aba26b078d64a

封存提示词（专属）

**system**

```text
You are given an input consisting of one or more uppercase English letter codes separated by spaces. Your task is to process these codes as follows:

1. Parse the input to extract each individual uppercase letter code.
2. Remove any duplicate codes so that only distinct codes remain.
3. Sort the distinct codes in alphabetical (lexicographic) order.
4. Join the sorted codes into a single string using a vertical bar (|) as the separator, with no spaces around the separator.

Return only the final joined string as your output. Do not include any explanation, labels, or additional text.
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
  "id": "chatcmpl-cc09b6c50428402bb5e62dff",
  "object": "chat.completion",
  "created": 1798048736,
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
    "prompt_tokens": 155,
    "completion_tokens": 2,
    "total_tokens": 157,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 155,
    "prompt_ms": 77.5,
    "prompt_per_token_ms": 0.5,
    "prompt_per_second": 2000.0,
    "predicted_n": 2,
    "predicted_ms": 11.4,
    "predicted_per_token_ms": 5.7,
    "predicted_per_second": 175.4,
    "read_ms": 77.2,
    "read_per_second": 2007.8,
    "decode_windows": 2,
    "decode_window_tokens": 2,
    "draft_n": 5,
    "draft_n_accepted": 2
  }
}
```

## 整数序列的跨度

自拟用例 5 / 5 通过 · pass

### 构建 1 · 整体交付

请求 SHA-256　a5ef8100f61e6685017ba3f7bab40e2f95bb2184458f29116bc87a9008a966c8

求解职责（公共）　·　任务适配（公共）　·　工作草稿与提交分界（公共）　·　交付要求（公共）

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

[Task-Specific Requirements]
Implement the given task as a Python function.

Use the exact Python function header provided in
the input, including the function name, parameters,
default values, and type annotations.

The supplied module preamble will already be available
in the final program.

Place any additional imports and private helper
functions inside the function body.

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
  "id": "chatcmpl-3a157245379e41069249c540",
  "object": "chat.completion",
  "created": 1798048406,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Working Notes]\nThe task requires computing the range (max - min) of a nonempty list of integers without modifying the original list. The function should:\n1. Find the maximum value in the list\n2. Find the minimum value in the list\n3. Return the difference (max - min)\n4. Not modify the input list\n\nSince the list is guaranteed to be nonempty, we don't need to handle empty list cases. We can use Python's built-in `max()` and `min()` functions which don't modify the list.\n\n[Solution]\ndef span(values):\n    return max(values) - min(values)"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 410,
    "completion_tokens": 135,
    "total_tokens": 545,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 410,
    "prompt_ms": 79.5,
    "prompt_per_token_ms": 0.194,
    "prompt_per_second": 5157.2,
    "predicted_n": 135,
    "predicted_ms": 221.4,
    "predicted_per_token_ms": 1.64,
    "predicted_per_second": 609.8,
    "read_ms": 79.2,
    "read_per_second": 5176.8,
    "decode_windows": 33,
    "decode_window_tokens": 135,
    "draft_n": 132,
    "draft_n_accepted": 102
  }
}
```

### 封存产物

```text
def span(values):
    return max(values) - min(values)
```

## 最长连续达标天数

自拟用例 6 / 6 通过 · pass

### 构建 1 · 整体交付

请求 SHA-256　53187e34566ea4f9f5538e14f3cac8314daf57f605c36444669887c8aad0abe9

求解职责（公共）　·　任务适配（公共）　·　工作草稿与提交分界（公共）　·　交付要求（公共）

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

[Task-Specific Requirements]
Implement the given task as a Python function.

Use the exact Python function header provided in
the input, including the function name, parameters,
default values, and type annotations.

The supplied module preamble will already be available
in the final program.

Place any additional imports and private helper
functions inside the function body.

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
  "id": "chatcmpl-2920fe09c7324fd596d68825",
  "object": "chat.completion",
  "created": 1798048411,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Working Notes]\nThe task requires finding the longest consecutive run of days where the reading is at least the threshold. A None value breaks the run. I need to iterate through the list, tracking the current streak and the maximum streak found.\n\n[Solution]\ndef longest_streak(readings, threshold):\n    max_streak = 0\n    current_streak = 0\n    \n    for reading in readings:\n        if reading is not None and reading >= threshold:\n            current_streak += 1\n            if current_streak > max_streak:\n                max_streak = current_streak\n        else:\n            current_streak = 0\n    \n    return max_streak"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 438,
    "completion_tokens": 145,
    "total_tokens": 583,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 438,
    "prompt_ms": 81.4,
    "prompt_per_token_ms": 0.186,
    "prompt_per_second": 5380.8,
    "predicted_n": 145,
    "predicted_ms": 207.5,
    "predicted_per_token_ms": 1.431,
    "predicted_per_second": 698.8,
    "read_ms": 81.1,
    "read_per_second": 5400.7,
    "decode_windows": 34,
    "decode_window_tokens": 145,
    "draft_n": 153,
    "draft_n_accepted": 111
  }
}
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
