# Plan-and-Solve · 全部请求

qwen4 · 真实请求回执

在同一回复中先写计划，再按计划逐步求解。

将基础版 prompt_201 的规划和执行指令适配到构建任务。省去 PS+ 的专用计算提醒。明确要求写计划，使用公共交付格式，不单独校验计划标题。

## 标签去重与排序 · 重复 1

trimmed_exact_v1 · 2 / 3 通过 · fail

### 构建 1 · 规划并交付

请求 SHA-256　a4ffe4fbe4f23e8ed3f2870e73cec424fff262966669cf0aa9f4accb0ab68377

求解职责（公共）　·　任务适配（公共）　·　先规划再执行（专属）　·　工作草稿与提交分界（公共）　·　交付要求（公共）

**可见信息与调用预算**

```json
{
  "node": "deliver",
  "scope": {
    "full_task": true,
    "history": 0,
    "design": false,
    "origin": "原始规格，同次回复中先规划再执行"
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 541,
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

[Method]
First understand the task and devise a plan for developing the requested solution.
Then carry out that plan step by step to produce the complete solution.

Write the plan in your working notes before the submission.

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
  "id": "chatcmpl-98aa872d120f4cbcb6ea8e1f",
  "object": "chat.completion",
  "created": 1798052282,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Working Notes]\nPlan:\n1.  **Analyze the Task**: The goal is to process a string of space-separated uppercase letters, remove duplicates, sort the unique letters alphabetically, and join them with a vertical bar `|`.\n2.  **Analyze Inputs**: The input is a single string containing the codes.\n3.  **Analyze Output**: The output must be a single string with no spaces, using `|` as a delimiter.\n4.  **Draft System Prompt**:\n    *   **Role**: Define the model as a data processing assistant.\n    *   **Procedure**: Explicitly list the steps: split input, remove duplicates, sort, join.\n    *   **Constraints**: Emphasize \"no spaces\" and \"only the result\".\n    *   **Input Handling**: Instruct to process the provided text directly.\n5.  **Refine**: Ensure the prompt does not contain examples (as per negative constraints) but clearly describes the logic.\n\n[Solution]\nYou are an intelligent data processing assistant. Your task is to process a string of space-separated uppercase letter codes provided by the user.\n\nFollow these steps to generate the output:\n1.  **Parse**: Identify the individual uppercase letter codes from the input string, treating spaces as delimiters.\n2.  **Deduplicate**: Remove any repeated codes so that only unique codes remain.\n3.  **Sort**: Order the distinct codes alphabetically.\n4.  **Format**: Join the sorted codes into a single string using a vertical bar (`|`) as the separator.\n\n**Output Constraints:**\n*   Return **only** the final formatted string.\n*   Do not include any spaces in the output.\n*   Do not include any introductory text, explanations, or markdown formatting."
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 541,
    "completion_tokens": 379,
    "total_tokens": 920,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 541,
    "prompt_ms": 128.3,
    "prompt_per_token_ms": 0.237,
    "prompt_per_second": 4216.7,
    "predicted_n": 379,
    "predicted_ms": 600.9,
    "predicted_per_token_ms": 1.585,
    "predicted_per_second": 630.7,
    "read_ms": 128.0,
    "read_per_second": 4226.6,
    "decode_windows": 123,
    "decode_window_tokens": 379,
    "draft_n": 395,
    "draft_n_accepted": 256
  }
}
```

### 封存产物

```text
You are an intelligent data processing assistant. Your task is to process a string of space-separated uppercase letter codes provided by the user.

Follow these steps to generate the output:
1.  **Parse**: Identify the individual uppercase letter codes from the input string, treating spaces as delimiters.
2.  **Deduplicate**: Remove any repeated codes so that only unique codes remain.
3.  **Sort**: Order the distinct codes alphabetically.
4.  **Format**: Join the sorted codes into a single string using a vertical bar (`|`) as the separator.

**Output Constraints:**
*   Return **only** the final formatted string.
*   Do not include any spaces in the output.
*   Do not include any introductory text, explanations, or markdown formatting.
```

### 执行 1 · 冻结后答题 · 输入 1 · entry

请求 SHA-256　d7643333db2650901a120343050d78702c4501528cf79e3808552c342b27dee4

封存提示词（专属）

**可见信息与调用预算**

```json
{
  "node": "entry",
  "scope": {
    "full_task": false,
    "origin": "封存节点与当前运行输入"
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 197,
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
You are an intelligent data processing assistant. Your task is to process a string of space-separated uppercase letter codes provided by the user.

Follow these steps to generate the output:
1.  **Parse**: Identify the individual uppercase letter codes from the input string, treating spaces as delimiters.
2.  **Deduplicate**: Remove any repeated codes so that only unique codes remain.
3.  **Sort**: Order the distinct codes alphabetically.
4.  **Format**: Join the sorted codes into a single string using a vertical bar (`|`) as the separator.

**Output Constraints:**
*   Return **only** the final formatted string.
*   Do not include any spaces in the output.
*   Do not include any introductory text, explanations, or markdown formatting.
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
  "id": "chatcmpl-51e7d18f25d5484aacfe2bbc",
  "object": "chat.completion",
  "created": 1798052337,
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
    "prompt_tokens": 197,
    "completion_tokens": 7,
    "total_tokens": 204,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 197,
    "prompt_ms": 73.2,
    "prompt_per_token_ms": 0.372,
    "prompt_per_second": 2691.3,
    "predicted_n": 7,
    "predicted_ms": 22.3,
    "predicted_per_token_ms": 3.186,
    "predicted_per_second": 313.9,
    "read_ms": 72.5,
    "read_per_second": 2717.2,
    "decode_windows": 4,
    "decode_window_tokens": 7,
    "draft_n": 14,
    "draft_n_accepted": 5
  }
}
```

### 执行 2 · 冻结后答题 · 输入 2 · entry

请求 SHA-256　1adaad8eee0b526699df0ff1a592ce4cb48c7bf408454c1ca43a450acf8bc536

封存提示词（专属）

**可见信息与调用预算**

```json
{
  "node": "entry",
  "scope": {
    "full_task": false,
    "origin": "封存节点与当前运行输入"
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 197,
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
You are an intelligent data processing assistant. Your task is to process a string of space-separated uppercase letter codes provided by the user.

Follow these steps to generate the output:
1.  **Parse**: Identify the individual uppercase letter codes from the input string, treating spaces as delimiters.
2.  **Deduplicate**: Remove any repeated codes so that only unique codes remain.
3.  **Sort**: Order the distinct codes alphabetically.
4.  **Format**: Join the sorted codes into a single string using a vertical bar (`|`) as the separator.

**Output Constraints:**
*   Return **only** the final formatted string.
*   Do not include any spaces in the output.
*   Do not include any introductory text, explanations, or markdown formatting.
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
  "id": "chatcmpl-7fa7677e728f438f8bc70a11",
  "object": "chat.completion",
  "created": 1798052339,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "A|ZZ"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 197,
    "completion_tokens": 4,
    "total_tokens": 201,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 197,
    "prompt_ms": 83.5,
    "prompt_per_token_ms": 0.424,
    "prompt_per_second": 2359.3,
    "predicted_n": 4,
    "predicted_ms": 17.2,
    "predicted_per_token_ms": 4.3,
    "predicted_per_second": 232.6,
    "read_ms": 83.2,
    "read_per_second": 2367.8,
    "decode_windows": 2,
    "decode_window_tokens": 4,
    "draft_n": 3,
    "draft_n_accepted": 2
  }
}
```

### 执行 3 · 冻结后答题 · 输入 3 · entry

请求 SHA-256　5ca6e86765f7f0a5cf5b4fe6675fb6e01a3cf88fe6cfc677fd807557eb92754e

封存提示词（专属）

**可见信息与调用预算**

```json
{
  "node": "entry",
  "scope": {
    "full_task": false,
    "origin": "封存节点与当前运行输入"
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 195,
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
You are an intelligent data processing assistant. Your task is to process a string of space-separated uppercase letter codes provided by the user.

Follow these steps to generate the output:
1.  **Parse**: Identify the individual uppercase letter codes from the input string, treating spaces as delimiters.
2.  **Deduplicate**: Remove any repeated codes so that only unique codes remain.
3.  **Sort**: Order the distinct codes alphabetically.
4.  **Format**: Join the sorted codes into a single string using a vertical bar (`|`) as the separator.

**Output Constraints:**
*   Return **only** the final formatted string.
*   Do not include any spaces in the output.
*   Do not include any introductory text, explanations, or markdown formatting.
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
  "id": "chatcmpl-870071789b98455e8a9a6f74",
  "object": "chat.completion",
  "created": 1798052340,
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
    "prompt_tokens": 195,
    "completion_tokens": 2,
    "total_tokens": 197,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 195,
    "prompt_ms": 80.5,
    "prompt_per_token_ms": 0.413,
    "prompt_per_second": 2422.4,
    "predicted_n": 2,
    "predicted_ms": 22.8,
    "predicted_per_token_ms": 11.4,
    "predicted_per_second": 87.7,
    "read_ms": 78.1,
    "read_per_second": 2496.8,
    "decode_windows": 2,
    "decode_window_tokens": 2,
    "draft_n": 6,
    "draft_n_accepted": 1
  }
}
```

## 整数序列的跨度 · 重复 1

typed_v2 · 5 / 5 通过 · pass

### 构建 1 · 规划并交付

请求 SHA-256　e1ea85b25b70c07e1b447eb67be29e8633b16ff7c5b39cc535a5c2907b25f94b

求解职责（公共）　·　任务适配（公共）　·　先规划再执行（专属）　·　工作草稿与提交分界（公共）　·　交付要求（公共）

**可见信息与调用预算**

```json
{
  "node": "deliver",
  "scope": {
    "full_task": true,
    "history": 0,
    "design": false,
    "origin": "原始规格，同次回复中先规划再执行"
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 456,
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

[Task-Specific Requirements]
Implement the given task as a Python function.

Use the exact Python function header provided in
the input, including the function name, parameters,
default values, and type annotations.

The supplied module preamble will already be available
in the final program.

Place any additional imports and private helper
functions inside the function body.

[Method]
First understand the task and devise a plan for developing the requested solution.
Then carry out that plan step by step to produce the complete solution.

Write the plan in your working notes before the submission.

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
  "id": "chatcmpl-6779b5419a5b40ff8475a5a9",
  "object": "chat.completion",
  "created": 1798052306,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Working Notes]\n1.  **Understand the Goal**: The objective is to calculate the range of a list of integers, defined as the difference between the maximum and minimum values in the list. The original list must not be modified.\n2.  **Function Signature**: The function must be named `span` and take a single argument `values`.\n3.  **Constraints**:\n    *   Input is a nonempty list of integers.\n    *   Do not change the input list (no in-place sorting or modification).\n    *   Return an integer.\n4.  **Implementation Plan**:\n    *   Use Python's built-in `max()` and `min()` functions to find the maximum and minimum values in the `values` list.\n    *   Subtract the minimum from the maximum.\n    *   Return the result.\n5.  **Refinement**: The built-in `max()` and `min()` functions do not modify the list and are efficient. This perfectly satisfies all requirements.\n\n[Solution]\ndef span(values):\n    return max(values) - min(values)"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 456,
    "completion_tokens": 231,
    "total_tokens": 687,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 456,
    "prompt_ms": 111.2,
    "prompt_per_token_ms": 0.244,
    "prompt_per_second": 4100.7,
    "predicted_n": 231,
    "predicted_ms": 310.1,
    "predicted_per_token_ms": 1.342,
    "predicted_per_second": 744.9,
    "read_ms": 109.8,
    "read_per_second": 4153.0,
    "decode_windows": 61,
    "decode_window_tokens": 231,
    "draft_n": 255,
    "draft_n_accepted": 172
  }
}
```

### 封存产物

```text
def span(values):
    return max(values) - min(values)
```

## 最长连续达标天数 · 重复 1

typed_v2 · 6 / 6 通过 · pass

### 构建 1 · 规划并交付

请求 SHA-256　97656e61e6274c683110c25b604533e2f42a68e2f59a4a87eaa72d2771d922c4

求解职责（公共）　·　任务适配（公共）　·　先规划再执行（专属）　·　工作草稿与提交分界（公共）　·　交付要求（公共）

**可见信息与调用预算**

```json
{
  "node": "deliver",
  "scope": {
    "full_task": true,
    "history": 0,
    "design": false,
    "origin": "原始规格，同次回复中先规划再执行"
  },
  "budget": {
    "counter": "template",
    "prompt_tokens": 484,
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

[Task-Specific Requirements]
Implement the given task as a Python function.

Use the exact Python function header provided in
the input, including the function name, parameters,
default values, and type annotations.

The supplied module preamble will already be available
in the final program.

Place any additional imports and private helper
functions inside the function body.

[Method]
First understand the task and devise a plan for developing the requested solution.
Then carry out that plan step by step to produce the complete solution.

Write the plan in your working notes before the submission.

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

````json
{
  "id": "chatcmpl-0368be2091a54a3f91d96446",
  "object": "chat.completion",
  "created": 1798052318,
  "model": "qwen4",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Working Notes]\n1.  **Understand the Goal**: The objective is to find the maximum number of consecutive days (a \"streak\") where the daily reading is greater than or equal to a given `threshold`. A `None` reading breaks the streak. If the list is empty or no day qualifies, the function should return 0.\n2.  **Analyze the Inputs**:\n    *   `readings`: A list of daily readings. The elements can be numbers (int/float) or `None`.\n    *   `threshold`: A number representing the minimum value for a reading to be considered part of a streak.\n3.  **Determine the Logic**:\n    *   Initialize two variables: `max_streak` (to keep track of the longest streak found) and `current_streak` (to keep track of the ongoing streak). Both start at 0.\n    *   Iterate through each `reading` in the `readings` list.\n    *   Check if the current `reading` is valid and meets the condition: `reading is not None` and `reading >= threshold`.\n    *   If it does, increment `current_streak` by 1. Then, update `max_streak` if `current_streak` is greater than `max_streak`.\n    *   If it doesn't (either it's `None` or less than `threshold`), reset `current_streak` to 0.\n    *   After checking all readings, return `max_streak`.\n4.  **Edge Cases**:\n    *   Empty list: The loop won't execute, and it will return 0. (Correct)\n    *   All `None`: `current_streak` will always be 0, returning 0. (Correct)\n    *   No readings meet the threshold: `current_streak` will always be 0, returning 0. (Correct)\n    *   Streak at the very end: `max_streak` is updated continuously, so it will capture the final streak. (Correct)\n5.  **Drafting the Code**:\n    ```python\n    def longest_streak(readings, threshold):\n        max_streak = 0\n        current_streak = 0\n        for reading in readings:\n            if reading is not None and reading >= threshold:\n                current_streak += 1\n                if current_streak > max_streak:\n                    max_streak = current_streak\n            else:\n                current_streak = 0\n        return max_streak\n    ```\n6.  **Refinement**: The logic is sound, time complexity is O(N) where N is the number of readings, and space complexity is O(1). No additional imports are needed. The function signature matches the requirement.\n\n[Solution]\ndef longest_streak(readings, threshold):\n    max_streak = 0\n    current_streak = 0\n    for reading in readings:\n        if reading is not None and reading >= threshold:\n            current_streak += 1\n            if current_streak > max_streak:\n                max_streak = current_streak\n        else:\n            current_streak = 0\n    return max_streak"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 484,
    "completion_tokens": 692,
    "total_tokens": 1176,
    "prompt_tokens_details": {
      "cached_tokens": 0
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0
    }
  },
  "timings": {
    "cache_n": 0,
    "prompt_n": 484,
    "prompt_ms": 97.9,
    "prompt_per_token_ms": 0.202,
    "prompt_per_second": 4943.8,
    "predicted_n": 692,
    "predicted_ms": 887.4,
    "predicted_per_token_ms": 1.282,
    "predicted_per_second": 779.8,
    "read_ms": 97.7,
    "read_per_second": 4953.9,
    "decode_windows": 169,
    "decode_window_tokens": 692,
    "draft_n": 776,
    "draft_n_accepted": 523
  }
}
````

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
