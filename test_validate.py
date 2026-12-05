"""评测结果复核工具的校验逻辑单元测试。"""
import unittest

from validate import check_rows, compute_asr, check_eps


def make_row(sid, flag="1", eps="0.03"):
    return {
        "sample_id": sid,
        "image_id": "img_" + sid,
        "text_prompt": "What is in the image?",
        "model": "demo-vlm-0.1",
        "clean_answer": "cat",
        "adv_answer": "dog",
        "attack_success": flag,
        "eps": eps,
    }


class TestValidate(unittest.TestCase):
    def test_valid_rows_pass(self):
        rows = [make_row("S001"), make_row("S002", "0")]
        self.assertEqual(check_rows(rows, 2), [])

    def test_duplicate_id_is_detected(self):
        rows = [make_row("S001"), make_row("S001")]
        errors = check_rows(rows, 2)
        self.assertTrue(any("重复" in e for e in errors))

    def test_bad_flag_is_detected(self):
        rows = [make_row("S001", "yes")]
        errors = check_rows(rows, 1)
        self.assertTrue(any("attack_success" in e for e in errors))

    def test_asr_and_eps(self):
        rows = [make_row("S001", "1"), make_row("S002", "0")]
        self.assertAlmostEqual(compute_asr(rows), 0.5)
        self.assertEqual(check_eps(rows, 0.03), [])
        self.assertEqual(check_eps(rows, 0.05), ["S001", "S002"])


if __name__ == "__main__":
    unittest.main()
