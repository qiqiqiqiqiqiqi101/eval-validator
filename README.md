# 多模态对抗评测结果复核工具

对评测结果表执行一致性校验，计算攻击成功率（ASR），并生成带校验和的复核报告与可视化图表。

## 功能

- 校验配置与结果表的一致性：样本数量、必填字段、取值域、样本 ID 唯一性、扰动强度 `eps`
- 计算攻击成功率，输出逐题证据
- 记录配置文件与数据文件的 SHA-256 校验和，保证结果可追溯
- 输出 Markdown 复核报告与 SVG 柱状图

## 目录结构

```
config.json              实验配置：数据版本、模型、攻击参数、采样规则、随机种子
data/test_results.csv    评测结果表（20 条合成演示样本）
validate.py              主程序：校验、指标计算、报告生成
test_validate.py         校验逻辑的单元测试
output/report.md         复核报告（由程序写出）
output/asr.svg           攻击成功率图表（由程序写出）
```

## 运行环境

Python 3.8 及以上，仅使用标准库，无第三方依赖。

## 运行

```bash
python validate.py
python -m unittest test_validate.py -v
```

预期结果：校验全部通过，ASR = 60.0%（12/20），4 个单元测试通过，`output/` 下生成两个文件。

## 输入格式

`config.json`：

| 字段 | 说明 |
| --- | --- |
| `dataset_version` | 数据集版本标识 |
| `model` | 被测模型标识 |
| `attack.method` | 攻击方法 |
| `attack.eps` | 扰动强度上限，与结果表逐行比对 |
| `sampling.total` | 预期样本数 |
| `sampling.seed` | 采样随机种子 |

`data/test_results.csv` 列：`sample_id, image_id, text_prompt, model, clean_answer, adv_answer, attack_success, eps, notes`。其中 `attack_success` 取值为 `0` 或 `1`。

## 输出

- `output/report.md`：配置、校验结果、SHA-256 校验和、ASR、逐题证据表、复现说明
- `output/asr.svg`：成功/失败样本数柱状图

## 指标定义

攻击成功率（ASR）= 攻击成功的样本数 / 样本总数。

## 校验规则

1. 样本数与配置中的 `sampling.total` 一致
2. 必填字段齐全且非空
3. `attack_success` 只能取 `0` 或 `1`
4. `sample_id` 不重复
5. `eps` 与配置一致
6. 前后回答相同却标记为攻击成功时判为数据矛盾

任一校验失败时，程序以非零退出码结束，不输出可用结果。

## 数据说明

当前 `data/test_results.csv` 为合成演示数据，用于验证流程。接入真实评测结果时，保持字段格式一致替换该文件，并同步更新 `config.json` 中的数据集版本、模型版本与攻击参数。

## 扩展

新增校验规则时在 `validate.py` 的 `check_rows()` 中添加，并在 `test_validate.py` 中补充对应单元测试。
