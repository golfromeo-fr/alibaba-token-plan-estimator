# Alibaba Token Plan - measured credit rates

_Generated 2026-12-18T18:28:51+08:00 - tier lite (20,000 credits / $6) - credits per 1M tokens, median over sessions - night window 22:00-08:00 UTC+8 (15:00-01:00 CET)_

## Rates by window

| Model | Window | sessions | thinking | Output | Input | Cached input | rel (output, day) |
|---|---|---:|---|---:|---:|---:|---:|
| qwen4-35b-a3b | day | 1 | off | 261.7 | 43.6 | 2.2 | 1.00 |
| qwen3.8-flash | day | 5 | off | 277.7 | 82.2 | 10.2 | 1.06 |
| qwen3.8-flash | night | 4 | off | 111.1 | 32.9 | 4.1 | - |
| deepseek-v4.1-flash-1017 | day | 1 | off | 822.2 | 205.7 | - | 3.14 |
| deepseek-v4.1-flash-1214 | day | 4 | off | 822.2 | 205.7 | 4.4 | 3.14 |
| deepseek-v4.1-flash-1214 | night | 3 | off | 410.8 | 102.5 | 2.2 | - |
| deepseek-v4-pro-0813 | day | 1 | off | 2,774.2 | 924.7 | - | 10.60 |
| glm-5.3 | day | 1 | on | 2,876.7 | 822.2 | - | 10.99 |
| glm-5.4 | day | 1 | on | 2,878.9 | 821.5 | - | 11.00 |
| qwen4-max | day | 1 | off | 3,271.5 | 1,090.5 | - | 12.50 |
| qwen4-max | night | 2 | off | 3,271.5 | 1,090.5 | 54.5 | - |
| qwen3.8-max | day | 1 | off | 3,599.4 | 1,199.6 | - | 13.75 |

## Night vs day

| Model | Output day | Output night | night/day | documented night price | Input day | Input night | night/day |
|---|---:|---:|---:|---:|---:|---:|---:|
| qwen3.8-flash | 277.7 | 111.1 | 0.40 | 40% of day | 82.2 | 32.9 | 0.40 |
| deepseek-v4.1-flash-1214 | 822.2 | 410.8 | 0.50 | 50% of day | 205.7 | 102.5 | 0.50 |
| qwen4-max | 3,271.5 | 3,271.5 | 1.00 | none | 1,090.5 | 1,090.5 | 1.00 |

## Sessions

| UTC+8 | local (+0100) | Model | Window | Output | Input | Cached input | replicate spread | status |
|---|---|---|---|---:|---:|---:|---:|---|
| 12-16 19:20 | 12-16 12:20 | qwen3.8-flash | day | 277.7 | 82.2 | 10.2 | 0.0% | ok |
| 12-16 19:25 | 12-16 12:25 | qwen3.8-flash | day | 277.7 | 82.2 | 10.2 | 0.0% | ok |
| 12-16 19:27 | 12-16 12:27 | deepseek-v4.1-flash-1214 | day | 822.2 | 205.7 | 4.4 | 0.0% | ok |
| 12-16 19:31 | 12-16 12:31 | deepseek-v4-pro-0813 | day | 2,774.2 | 924.7 | - | -% | ok |
| 12-16 19:32 | 12-16 12:32 | qwen4-max | day | 3,271.5 | 1,090.5 | - | -% | ok |
| 12-16 19:33 | 12-16 12:33 | qwen3.8-max | day | 3,599.4 | 1,199.6 | - | -% | ok |
| 12-16 19:37 | 12-16 12:37 | deepseek-v4.1-flash-1017 | day | 822.2 | 205.7 | - | -% | ok |
| 12-16 19:38 | 12-16 12:38 | glm-5.3 | day | 2,876.7 | 822.2 | - | -% | ok |
| 12-16 19:39 | 12-16 12:39 | glm-5.4 | day | 2,878.9 | 821.5 | - | -% | ok |
| 12-16 21:32 | 12-16 14:32 | qwen3.8-flash | day | 277.7 | 82.2 | 10.2 | 0.0% | ok |
| 12-16 21:34 | 12-16 14:34 | deepseek-v4.1-flash-1214 | day | 822.2 | 205.7 | 4.4 | 0.0% | ok |
| 12-16 23:02 | 12-16 16:02 | qwen3.8-flash | night | 111.1 | 32.9 | 4.1 | 0.0% | ok |
| 12-16 23:04 | 12-16 16:04 | deepseek-v4.1-flash-1214 | night | 410.8 | 102.5 | 2.2 | 0.0% | ok |
| 12-17 07:02 | 12-17 00:02 | qwen3.8-flash | night | 111.1 | 32.9 | 4.1 | 0.0% | ok |
| 12-17 07:04 | 12-17 00:04 | deepseek-v4.1-flash-1214 | night | 410.8 | 102.5 | 2.2 | 0.0% | ok |
| 12-17 07:52 | 12-17 00:52 | qwen3.8-flash | night | 111.1 | 32.9 | 4.1 | 0.0% | ok |
| 12-17 07:54 | 12-17 00:54 | deepseek-v4.1-flash-1214 | night | 410.8 | 102.5 | 2.2 | 0.0% | ok |
| 12-17 08:12 | 12-17 01:12 | qwen3.8-flash | day | 277.7 | 82.2 | 10.2 | 0.0% | ok |
| 12-17 08:14 | 12-17 01:14 | deepseek-v4.1-flash-1214 | day | 822.2 | 205.7 | 4.4 | 0.0% | ok |
| 12-17 08:32 | 12-17 01:32 | qwen3.8-flash | day | 277.7 | 82.2 | 10.2 | 0.0% | ok |
| 12-17 08:34 | 12-17 01:34 | deepseek-v4.1-flash-1214 | day | 822.2 | 205.7 | 4.4 | 0.0% | ok |
| 12-18 06:25 | 12-17 23:25 | qwen3.8-flash | night | 111.1 | 32.9 | 4.1 | -% | ok |
| 12-18 06:29 | 12-17 23:29 | qwen4-max | night | 3,271.5 | 1,090.5 | 54.5 | -% | ok |
| 12-18 06:37 | 12-17 23:37 | qwen4-max | night | 3,271.5 | 1,090.5 | 54.5 | -% | ok |
| 12-18 18:27 | 12-18 11:27 | qwen4-35b-a3b | day | 261.7 | 43.6 | 2.2 | -% | ok |
