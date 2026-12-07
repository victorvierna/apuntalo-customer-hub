"""No log of the pipeline is redacted (2.8.6).

Runs the reader and the gateway with invented data through every path that
logs, and fails if any field comes out as ``[REDACTED]``. If it fails, either
the field is safe and goes into ``ALLOWED_FIELDS``, or it may hold customer data
and has to be removed from the call.

When a module adds new logs, add here the case that writes them.
"""

from datetime import timedelta
from unittest import mock

from modules.channels.instagram import poller
from modules.channels.instagram.errors import InstagramCliError
from modules.channels.instagram.send_patch import warn_if_send_patch_missing
from modules.channels.instagram.tests.test_poller import THREAD_A, THREAD_B, FakeAdapter, msg
from modules.gateway import run_once
from modules.observability.logs import REDACTED
from shared.db.queue import MAX_WAIT
from shared.db.tests.helpers import T0, DatabaseTestCase

from .helpers import capture_logs


class PipelineLogsTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.account = self.add_account()
        self.adapter = FakeAdapter()

    def poll(self, at):
        self.adapter.now = at
        return poller.poll_once(self.conn, self.adapter, self.account, self.adapter.clock)

    def test_no_field_is_redacted(self):
        with capture_logs() as events:
            # The inbox is full (10 conversations) and one cannot be read.
            self.adapter.add(THREAD_A, msg("a0", -60))
            self.adapter.add(THREAD_B, msg("b0", -60, thread_id=THREAD_B))
            for n in range(8):
                thread = f"34028236684171030000000000000000000010{n}"
                self.adapter.add(thread, msg(f"x{n}", -60, thread_id=thread))
            self.adapter.failing[THREAD_B] = InstagramCliError("timeout")
            self.poll(T0 - timedelta(minutes=30))

            # More new messages than the reader reads back: a gap.
            self.adapter.write(THREAD_A, *(msg(f"a{n}", n) for n in range(1, 4)))
            with mock.patch.object(poller, "MESSAGES_LIMIT", 1), mock.patch.object(poller, "MAX_PAGES", 1):
                self.poll(T0 + timedelta(minutes=5))

            # A burst that crashes, then the same burst processed.
            with mock.patch("modules.gateway.pipeline.create_run", side_effect=RuntimeError("crash")):
                run_once(self.conn, T0 + MAX_WAIT)
            run_once(self.conn, T0 + 2 * MAX_WAIT)

            warn_if_send_patch_missing("instagram-cli-that-does-not-exist")

        messages = {event["msg"] for event in events}
        for expected in (
            "inbox returned the maximum of conversations; older ones may be missing",
            "could not read conversation",
            "last known message not found in the pages read; messages may be lost",
            "gateway failed on burst",
            "span finished",
        ):
            self.assertIn(expected, messages)
        redacted = [event for event in events if REDACTED in event.values()]
        self.assertEqual(redacted, [], "add the field to ALLOWED_FIELDS or remove it from the call")
