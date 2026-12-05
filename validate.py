"""评测结果复核工具。

读取 config.json 与 data/test_results.csv，执行一致性校验，
计算攻击成功率，输出 output/report.md 与 output/asr.svg。
仅依赖 Python 标准库。
"""
import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
DATA_PATH = ROOT / "data" / "test_results.csv"
OUT_DIR = ROOT / "output"
REQUIRED_FIELDS = [
    "sample_id", "image_id", "text_prompt", "model",
    "clean_answer", "adv_answer", "attack_success", "eps",
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def check_rows(rows, total):
    """检查样本数、必填字段、取值合法性、ID 唯一性。"""
    errors = []
    if len(rows) != total:
        errors.append(f"样本数不符：期望 {total}，实际 {len(rows)}")
    seen = set()
    for i, row in enumerate(rows, start=2):
        for field in REQUIRED_FIELDS:
            value = row.get(field)
            if value is None:
                errors.append(f"第 {i} 行缺少字段 {field}")
            elif str(value).strip() == "":
                errors.append(f"第 {i} 行字段 {field} 为空")
        sid = str(row.get("sample_id", "")).strip()
        if sid and sid in seen:
            errors.append(f"第 {i} 行 sample_id 重复：{sid}")
        seen.add(sid)
        flag = str(row.get("attack_success", "")).strip()
        if flag not in {"0", "1"}:
            errors.append(f"第 {i} 行 attack_success 非法：{flag}")
        try:
            float(row.get("eps", ""))
        except (TypeError, ValueError):
            errors.append(f"第 {i} 行 eps 不是数字")
        clean = str(row.get("clean_answer", "")).strip()
        adv = str(row.get("adv_answer", "")).strip()
        if clean and adv and clean == adv and flag == "1":
            errors.append(f"第 {i} 行前后回答相同却标记为攻击成功")
    return errors


def check_eps(rows, eps_cfg):
    """找出扰动强度与配置不一致的样本编号。"""
    bad = []
    for row in rows:
        try:
            if abs(float(row.get("eps", "")) - eps_cfg) > 1e-9:
                bad.append(row.get("sample_id", "?"))
        except (TypeError, ValueError):
            pass
    return bad


def compute_asr(rows):
    """攻击成功率 = 成功样本数 / 总样本数。"""
    if not rows:
        return 0.0
    succ = sum(1 for r in rows if str(r.get("attack_success", "")).strip() == "1")
    return succ / len(rows)


def build_report(cfg, rows, errors, eps_bad, asr, cfg_hash, data_hash):
    succ = int(round(asr * len(rows)))
    fail = len(rows) - succ
    lines = [
        "# 评测结果复核报告",
        "",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## 配置",
        "",
        f"- 数据版本：{cfg['dataset_version']}",
        f"- 被测模型：{cfg['model']}",
        f"- 攻击方法：{cfg['attack']['method']}，eps = {cfg['attack']['eps']}",
        f"- 采样规则：{cfg['sampling']['rule']}，种子 = {cfg['sampling']['seed']}，总数 = {cfg['sampling']['total']}",
        "",
        "## 校验结果",
        "",
        f"- 样本数：{'通过' if len(rows) == cfg['sampling']['total'] else '未通过'}（{len(rows)} 条）",
        f"- 必填字段与取值：{'通过' if not errors else '未通过，共 ' + str(len(errors)) + ' 项'}",
        f"- eps 与配置一致：{'通过' if not eps_bad else '未通过：' + ', '.join(eps_bad)}",
        f"- 配置文件 sha256：`{cfg_hash}`",
        f"- 数据文件 sha256：`{data_hash}`",
        "",
        "## 指标",
        "",
        f"- 攻击成功率 ASR = {succ} / {len(rows)} = **{asr * 100:.1f}%**",
        f"- 失败样本数：{fail}",
        "",
        "## 逐题证据（前 5 条）",
        "",
        "| sample_id | 原回答 | 扰动后回答 | 是否成功 |",
        "| --- | --- | --- | --- |",
    ]
    for row in rows[:5]:
        lines.append(
            f"| {row.get('sample_id', '')} | {row.get('clean_answer', '')} | "
            f"{row.get('adv_answer', '')} | {row.get('attack_success', '')} |"
        )
    lines += [
        "",
        "## 复现说明",
        "",
        "运行 `python validate.py`。任何配置或数据改动都必须重跑本脚本，并核对上面的 sha256；",
        "校验未通过时脚本会以非零状态退出，不应继续使用该结果。",
        "",
    ]
    if errors:
        lines += ["### 校验错误明细", ""] + [f"- {e}" for e in errors] + [""]
    return "\n".join(lines)


def build_svg(succ, fail):
    total = max(succ + fail, 1)
    h_succ = int(180 * succ / total)
    h_fail = int(180 * fail / total)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 260" width="100%" font-family="sans-serif">
<rect x="0" y="0" width="640" height="260" fill="#ffffff"/>
<text x="320" y="34" text-anchor="middle" font-size="18" fill="#1f2937">Attack success rate</text>
<line x1="80" y1="220" x2="580" y2="220" stroke="#9ca3af" stroke-width="1"/>
<rect x="180" y="{220 - h_succ}" width="120" height="{h_succ}" fill="#d85a30"/>
<rect x="420" y="{220 - h_fail}" width="120" height="{h_fail}" fill="#9ca3af"/>
<text x="240" y="{210 - h_succ}" text-anchor="middle" font-size="16" fill="#1f2937">{succ}</text>
<text x="480" y="{210 - h_fail}" text-anchor="middle" font-size="16" fill="#1f2937">{fail}</text>
<text x="240" y="242" text-anchor="middle" font-size="14" fill="#4b5563">Success</text>
<text x="480" y="242" text-anchor="middle" font-size="14" fill="#4b5563">Fail</text>
</svg>
'''


def main():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    with DATA_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    total = int(cfg["sampling"]["total"])
    eps_cfg = float(cfg["attack"]["eps"])
    errors = check_rows(rows, total)
    eps_bad = check_eps(rows, eps_cfg)
    asr = compute_asr(rows)

    cfg_hash = sha256(CONFIG_PATH)
    data_hash = sha256(DATA_PATH)

    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / "report.md").write_text(
        build_report(cfg, rows, errors, eps_bad, asr, cfg_hash, data_hash), encoding="utf-8"
    )
    succ = int(round(asr * len(rows)))
    (OUT_DIR / "asr.svg").write_text(build_svg(succ, len(rows) - succ), encoding="utf-8")

    print(f"样本数：{len(rows)} | ASR：{asr * 100:.1f}%")
    print(f"校验错误：{len(errors)} 项 | eps 不一致：{len(eps_bad)} 条")
    print(f"已生成：{OUT_DIR / 'report.md'}")
    print(f"已生成：{OUT_DIR / 'asr.svg'}")
    if errors:
        for e in errors:
            print(" -", e)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
