"""The health and business views, on a real SQLite file with fixed dates.

Every id, name and text is invented. Never put real customer data here.
"""

import contextlib
import io
import json
from functools import cached_property
from pathlib import Path

from shared.db.init_db import init_db
from shared.db.tests.helpers import DatabaseTestCase

DAY1 = "2026-12-01"
DAY2 = "2026-12-02"


def at(day: str, time: str = "10:00:00") -> str:
    return f"{day}T{time}.000Z"


class ViewsTestCase(DatabaseTestCase):
    """Inserts the minimum rows each view reads. Has no tests of its own."""

    def rows(self, sql: str) -> list[tuple]:
        return [tuple(row) for row in self.conn.execute(sql)]

    def add_queue_row(self, account, message_id, status, enqueued_at=at(DAY1)):
        finished = None if status == "pending" else enqueued_at
        self.conn.execute(
            """
            INSERT INTO inbound_queue (channel_account_id, conversation_external_id,
                message_external_id, payload, status, enqueued_at, started_at, finished_at)
            VALUES (?, 'thread-1', ?, ?, ?, ?, ?, ?)
            """,
            (account, message_id, json.dumps({}), status, enqueued_at, finished, finished),
        )

    def add_run(self, started_at=at(DAY1), *, gateway_result="accepted", outcome=None, action=None):
        tier = {"answer": "slm", "handoff": "none"}.get(action)
        return self.conn.execute(
            """
            INSERT INTO processing_runs (gateway_result, action, tier, decided_by, outcome,
                started_at, finished_at)
            VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id
            """,
            (
                gateway_result,
                action,
                tier,
                "classifier" if action else None,
                outcome,
                started_at,
                started_at if outcome else None,
            ),
        ).fetchone()[0]

    def add_retrieval(self, run_id):
        self.conn.execute(
            "INSERT INTO faq_retrievals (run_id, faq_ref, rank) VALUES (?, 'ayuda/12-bonos/bonos.md', 1)",
            (run_id,),
        )

    def add_model_call(self, model="qwen3.5:4b", created_at=at(DAY1), *, status="ok",
                       is_fallback=0, latency_ms=1000, cost_micros=None):
        run_id = self.add_run()
        self.conn.execute(
            """
            INSERT INTO model_calls (run_id, purpose, provider, model, tier, status,
                is_fallback, latency_ms, cost_micros, created_at)
            VALUES (?, 'answer', 'ollama', ?, 'slm', ?, ?, ?, ?, ?)
            """,
            (run_id, model, status, is_fallback, latency_ms, cost_micros, created_at),
        )

    @cached_property
    def conversation_id(self):
        """One conversation (with its account, person and contact) for the handoffs."""
        account = self.add_account()
        person = self.conn.execute(
            "INSERT INTO people (created_at) VALUES (?) RETURNING id", (at(DAY1),)
        ).fetchone()[0]
        contact = self.conn.execute(
            """
            INSERT INTO contacts (person_id, channel, external_id, created_at)
            VALUES (?, 'instagram', '900', ?) RETURNING id
            """,
            (person, at(DAY1)),
        ).fetchone()[0]
        return self.conn.execute(
            """
            INSERT INTO conversations (channel_account_id, contact_id, external_id,
                last_message_at, created_at)
            VALUES (?, ?, 'thread-1', ?, ?) RETURNING id
            """,
            (account, contact, at(DAY1), at(DAY1)),
        ).fetchone()[0]

    def add_handoff(self, reason, created_at=at(DAY1)):
        self.conn.execute(
            "INSERT INTO handoffs (conversation_id, reason, created_at) VALUES (?, ?, ?)",
            (self.conversation_id, reason, created_at),
        )


class QueueHealthTest(ViewsTestCase):
    def test_pending_oldest_and_failed_per_account(self):
        busy = self.add_account()
        idle = self.add_account(handle="apuntalo_b", external_id="222")
        self.add_queue_row(busy, "m1", "pending", at(DAY1, "10:00:05"))
        self.add_queue_row(busy, "m2", "pending", at(DAY1, "10:00:01"))
        self.add_queue_row(busy, "m3", "done")
        self.add_queue_row(busy, "m4", "failed")

        rows = self.rows("SELECT * FROM v_queue_health ORDER BY channel_account_id")

        self.assertEqual(rows, [(busy, 2, at(DAY1, "10:00:01"), 1), (idle, 0, None, 0)])


class OpenRunsTest(ViewsTestCase):
    def test_only_accepted_runs_that_are_not_finished(self):
        open_run = self.add_run(at(DAY1, "10:05:00"))
        self.add_run(outcome="replied", action="answer")
        self.add_run(gateway_result="store_only", outcome="stored_only")

        self.assertEqual(self.rows("SELECT * FROM v_open_runs"), [(open_run, at(DAY1, "10:05:00"))])


class RunsDailyTest(ViewsTestCase):
    def test_finished_runs_per_day_and_outcome(self):
        self.add_run(at(DAY1), outcome="replied", action="answer")
        self.add_run(at(DAY1), outcome="replied", action="answer")
        self.add_run(at(DAY1), outcome="handed_off", action="handoff")
        self.add_run(at(DAY2), outcome="failed")
        self.add_run(at(DAY2))  # still open: not counted

        rows = self.rows("SELECT * FROM v_runs_daily ORDER BY day, outcome")

        self.assertEqual(
            rows, [(DAY1, "handed_off", 1), (DAY1, "replied", 2), (DAY2, "failed", 1)]
        )


class UngroundedRepliesTest(ViewsTestCase):
    def test_a_reply_without_faq_appears(self):
        grounded = self.add_run(outcome="replied", action="answer")
        self.add_retrieval(grounded)
        ungrounded = self.add_run(outcome="replied", action="answer")
        self.add_run(outcome="handed_off", action="handoff")  # no FAQ needed

        self.assertEqual(self.rows("SELECT run_id FROM v_ungrounded_replies"), [(ungrounded,)])

    def test_empty_when_every_reply_has_faq(self):
        run = self.add_run(outcome="replied", action="answer")
        self.add_retrieval(run)

        self.assertEqual(self.rows("SELECT * FROM v_ungrounded_replies"), [])


class ModelCallsDailyTest(ViewsTestCase):
    def test_calls_errors_fallbacks_latency_and_cost_per_day_and_model(self):
        self.add_model_call(latency_ms=1000)
        self.add_model_call(latency_ms=2001, status="timeout")
        self.add_model_call(latency_ms=3000, status="error", is_fallback=1)
        self.add_model_call("llm-de-prueba", latency_ms=4000, cost_micros=25000)
        self.add_model_call("llm-de-prueba", latency_ms=4000, cost_micros=36000)
        self.add_model_call(created_at=at(DAY2))

        rows = self.rows("SELECT * FROM v_model_calls_daily ORDER BY day, model")

        self.assertEqual(
            rows,
            [
                (DAY1, "ollama", "llm-de-prueba", 2, 0, 0, 0, 4000, 61000),
                (DAY1, "ollama", "qwen3.5:4b", 3, 1, 1, 1, 2000, None),
                (DAY2, "ollama", "qwen3.5:4b", 1, 0, 0, 0, 1000, None),
            ],
        )


class HandoffsDailyTest(ViewsTestCase):
    def test_handoffs_per_day_and_reason(self):
        self.add_handoff("out_of_faq", at(DAY1, "09:00:00"))
        self.add_handoff("out_of_faq", at(DAY1, "11:00:00"))
        self.add_handoff("low_confidence", at(DAY1))
        self.add_handoff("out_of_faq", at(DAY2))

        rows = self.rows("SELECT * FROM v_handoffs_daily ORDER BY day, reason")

        self.assertEqual(
            rows, [(DAY1, "low_confidence", 1), (DAY1, "out_of_faq", 2), (DAY2, "out_of_faq", 1)]
        )


class RecreateViewsTest(ViewsTestCase):
    def views(self) -> list[str]:
        rows = self.conn.execute("SELECT name FROM sqlite_schema WHERE type = 'view' ORDER BY name")
        return [row[0] for row in rows]

    def test_running_init_db_again_recreates_the_views_and_keeps_the_data(self):
        expected = self.views()
        self.conn.execute("DROP VIEW v_open_runs")
        self.conn.execute("CREATE VIEW v_renamed_long_ago AS SELECT 1")
        account = self.add_account()
        path = Path(self.conn.execute("PRAGMA database_list").fetchone()["file"])

        with contextlib.redirect_stdout(io.StringIO()) as out:
            init_db(path)

        self.assertIn("views updated", out.getvalue())
        self.assertEqual(self.views(), expected)
        self.assertEqual(self.rows("SELECT channel_account_id FROM v_queue_health"), [(account,)])
