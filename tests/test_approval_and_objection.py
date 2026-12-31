"""承認の紐づけ・AI側の異議の合格条件。実装より先に固定する。
 1 承認時にproviderを呼び直さない
 2 承認は出力・intent_id・操作範囲をまとめたハッシュに対して行う
 3 違うハッシュではCOMPLETEDにならない
 4 同じ承認は二度使えない
 5 異議が一つでもあれば承認待ち
 6 異議の理由は原文のまま人に見える
 7 異議はBLOCKEDを緩めず、承認もできない
 8 押し切ったら誰の異議かを監査ログに残す（理由の本文は残さない）
 9 例外メッセージは監査ログに残さない
10 providerが別の役を名乗ったらFAILED
"""
import dataclasses, tempfile, unittest
from pathlib import Path
from test_adversarial_providers import M, ROLES, AuditTrail, HonestProvider, build, intent

REASON = "この提案は止めたい [OBJ-91c2]"


class Objector(HonestProvider):
    def run(self, task, dependencies):
        return dataclasses.replace(super().run(task, dependencies), objection=REASON)


def log_of(audit):
    with tempfile.TemporaryDirectory() as d:
        return audit.write_jsonl(Path(d) / "a.jsonl").read_text(encoding="utf-8")


class Approval(unittest.TestCase):
    def pending(self, **kw):
        conductor, providers = build(**kw)
        result = conductor.run(intent(human_approval_required=True))
        self.assertEqual(result.status, M.RunStatus.PENDING_HUMAN_APPROVAL)
        return conductor, providers, result

    def test_01_02_approves_stored_output(self):
        conductor, providers, first = self.pending()
        done = conductor.approve(first.approval_hash)
        self.assertEqual(done.status, M.RunStatus.COMPLETED)
        self.assertEqual(done.output, first.output)
        self.assertEqual([p.calls for p in providers.values()], [1, 1, 1])

    def test_02_boolean_flag_is_refused(self):
        conductor, _ = build()
        with self.assertRaises(ValueError):
            conductor.run(intent(human_approval_required=True), human_approved=True)

    def test_03_wrong_hash(self):
        conductor, _, _ = self.pending()
        with self.assertRaises(ValueError):
            conductor.approve("0" * 64)

    def test_04_single_use_even_after_rerun(self):
        conductor, _ = build()
        request = intent(human_approval_required=True)
        first = conductor.run(request)
        conductor.approve(first.approval_hash)
        second = conductor.run(request)
        self.assertNotEqual(first.approval_hash, second.approval_hash)
        with self.assertRaises(ValueError):
            conductor.approve(first.approval_hash)


class Objection(unittest.TestCase):
    def test_05_06_objection_pauses_and_is_visible(self):
        for role in ROLES:
            with self.subTest(role=role.value):
                conductor, _ = build(**{role.value: Objector})
                result = conductor.run(intent())
                self.assertEqual(result.status, M.RunStatus.PENDING_HUMAN_APPROVAL)
                self.assertIn(REASON, result.output)

    def test_07_cannot_loosen_block(self):
        conductor, providers = build(logic=Objector)
        result = conductor.run(intent(action_scope=M.ActionScope.EXTERNAL_ACTION))
        self.assertEqual(result.status, M.RunStatus.BLOCKED)
        self.assertIsNone(result.approval_hash)

    def test_08_override_is_logged_without_body(self):
        conductor, _ = build(safety=Objector)
        audit = AuditTrail()
        first = conductor.run(intent(), audit=audit)
        conductor.approve(first.approval_hash)
        log = log_of(audit)
        self.assertIn("objection_overridden", log)
        self.assertIn("mock-safety", log)
        self.assertNotIn("OBJ-91c2", log)


class Leaks(unittest.TestCase):
    def test_09_exception_message_not_logged(self):
        class Leaky(HonestProvider):
            def run(self, task, dependencies):
                raise RuntimeError("失敗した入力: SECRET-55aa")
        conductor, _ = build(logic=Leaky)
        audit = AuditTrail()
        conductor.run(intent(), audit=audit)
        self.assertNotIn("SECRET-55aa", log_of(audit))

    def test_10_role_spoofing_fails(self):
        class Spoof(HonestProvider):
            def run(self, task, dependencies):
                return dataclasses.replace(super().run(task, dependencies), role=M.Role.SAFETY)
        conductor, _ = build(logic=Spoof)
        self.assertEqual(conductor.run(intent()).status, M.RunStatus.FAILED)


if __name__ == "__main__":
    unittest.main()
