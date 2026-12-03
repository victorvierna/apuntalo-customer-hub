"""The JSON logger: format, context, redaction, errors, span, version and setup."""

import contextlib
import io
import json
import logging
import os
import re
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from modules.observability import get_logger, log_context, setup_logging, span
from modules.observability import logs
from modules.observability.logs import REDACTED, code_version

from .helpers import capture_logs

log = get_logger("modules.observability.tests")


class FormatTest(unittest.TestCase):
    def test_one_json_object_with_the_fixed_keys_and_the_fields(self):
        with capture_logs() as events:
            log.info("burst accepted", messages=3)
        [event] = events
        self.assertEqual(event["level"], "INFO")
        self.assertEqual(event["msg"], "burst accepted")
        self.assertEqual(event["logger"], "modules.observability.tests")
        self.assertEqual(event["component"], "test")
        self.assertEqual(event["version"], "test")
        self.assertEqual(event["messages"], 3)

    def test_the_time_has_the_database_format(self):
        with capture_logs() as events:
            log.info("burst accepted")
        self.assertRegex(events[0]["ts"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")

    def test_the_level_filters(self):
        with capture_logs(level=logging.INFO) as events:
            log.debug("not shown")
        self.assertEqual(events, [])

    def test_third_party_logs_are_json_too_without_their_extras(self):
        with capture_logs() as events:
            logging.getLogger("some.library").warning("retrying %s", "GET", extra={"username": "ana"})
        [event] = events
        self.assertEqual(event["msg"], "retrying GET")
        self.assertNotIn("username", event)


class RedactionTest(unittest.TestCase):
    def test_a_field_outside_the_list_is_redacted(self):
        with capture_logs() as events:
            log.info("burst accepted", username="cliente.prueba", run_id=42)
        self.assertEqual(events[0]["username"], REDACTED)
        self.assertEqual(events[0]["run_id"], 42)

    def test_a_context_field_outside_the_list_is_redacted(self):
        with capture_logs() as events, log_context(username="cliente.prueba"):
            log.info("burst accepted")
        self.assertEqual(events[0]["username"], REDACTED)

    def test_a_field_never_replaces_the_fixed_keys(self):
        with capture_logs() as events:
            log.info("burst accepted", level="hola", ts="hola")
        self.assertEqual(events[0]["level"], "INFO")
        self.assertNotEqual(events[0]["ts"], REDACTED)


class ContextTest(unittest.TestCase):
    def test_everything_inside_carries_the_context_in_any_module(self):
        other = get_logger("modules.router.somewhere")
        with capture_logs() as events:
            with log_context(account_id=1):
                with log_context(run_id=42):
                    other.info("score below threshold")
                log.info("worker idle")
            log.info("worker stopped")
        inner, outer, after = events
        self.assertEqual((inner["account_id"], inner["run_id"]), (1, 42))
        self.assertEqual(outer["account_id"], 1)
        self.assertNotIn("run_id", outer)
        self.assertNotIn("account_id", after)

    def test_each_thread_has_its_own_context(self):
        start = threading.Barrier(2)

        def burst(run_id):
            with log_context(run_id=run_id):
                start.wait()
                log.info("burst accepted", messages=run_id)

        with capture_logs() as events:
            threads = [threading.Thread(target=burst, args=(n,)) for n in (1, 2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(len(events), 2)
        for event in events:
            self.assertEqual(event["run_id"], event["messages"])


class ErrorTest(unittest.TestCase):
    def test_an_expected_error_has_type_and_message_but_no_traceback(self):
        with capture_logs() as events:
            log.warning("could not read conversation", exc_info=TimeoutError("timed out"))
        [event] = events
        self.assertEqual(event["level"], "WARNING")
        self.assertEqual(event["error_type"], "TimeoutError")
        self.assertEqual(event["error_message"], "timed out")
        self.assertNotIn("traceback", event)

    def test_an_unexpected_error_has_the_whole_traceback_on_one_line(self):
        with capture_logs() as events:
            try:
                try:
                    {}["direction"]
                except KeyError as exc:
                    raise RuntimeError("broken burst") from exc
            except RuntimeError:
                log.exception("gateway failed on burst")
        [event] = events  # one line, although the traceback has many
        self.assertEqual(event["level"], "ERROR")
        self.assertEqual(event["error_type"], "RuntimeError")
        self.assertIn("KeyError", event["traceback"])  # the chained exception
        self.assertIn("RuntimeError: broken burst", event["traceback"])


class SpanTest(unittest.TestCase):
    def test_logs_the_duration_with_the_context(self):
        with capture_logs() as events:
            with span("gateway.process_burst", account_id=1):
                log.info("burst accepted")
            log.info("worker idle")
        inside, finished, after = events
        self.assertEqual(inside["account_id"], 1)
        self.assertEqual(finished["msg"], "span finished")
        self.assertEqual(finished["span"], "gateway.process_burst")
        self.assertEqual(finished["account_id"], 1)
        self.assertGreaterEqual(finished["duration_ms"], 0)
        self.assertNotIn("account_id", after)

    def test_logs_the_duration_even_if_the_block_fails(self):
        with capture_logs() as events, self.assertRaises(RuntimeError):
            with span("gateway.process_burst"):
                raise RuntimeError("crash")
        self.assertEqual(events[0]["msg"], "span finished")


class VersionTest(unittest.TestCase):
    def test_app_version_comes_first(self):
        with mock.patch.dict(os.environ, {"APP_VERSION": "1.2.3"}):
            self.assertEqual(code_version(), "1.2.3")

    def test_git_commit_with_dirty_suffix(self):
        def fake_git(command, **kwargs):
            if command[1] == "rev-parse":
                return subprocess.CompletedProcess(command, 0, stdout="bfa2c21\n")
            return subprocess.CompletedProcess(command, 1)  # diff --quiet: changes

        with mock.patch.dict(os.environ, {"APP_VERSION": ""}), mock.patch.object(
            logs.subprocess, "run", side_effect=fake_git
        ):
            self.assertEqual(code_version(), "bfa2c21-dirty")

    def test_unknown_without_git(self):
        with mock.patch.dict(os.environ, {"APP_VERSION": ""}), mock.patch.object(
            logs.subprocess, "run", side_effect=FileNotFoundError("git")
        ):
            self.assertEqual(code_version(), "unknown")


class SetupTest(unittest.TestCase):
    def setUp(self):
        root = logging.getLogger()
        saved = (root.level, root.handlers[:])
        tmp = tempfile.TemporaryDirectory()
        self.log_dir = Path(tmp.name) / "logs"
        self.addCleanup(tmp.cleanup)

        def restore():
            for handler in root.handlers:
                handler.close()
            root.setLevel(saved[0])
            root.handlers[:] = saved[1]

        self.addCleanup(restore)

    def setup(self, **env):
        stderr = io.StringIO()
        env = {"APP_VERSION": "bfa2c21", "LOG_DIR": "", "LOG_LEVEL": "", **env}
        with mock.patch.dict(os.environ, env), contextlib.redirect_stderr(stderr):
            setup_logging("gateway")
            with log_context(account_id=1):
                log.info("worker started")
            log.debug("not shown")
        return stderr.getvalue()

    def test_json_to_stderr_at_info(self):
        [line] = self.setup().splitlines()
        event = json.loads(line)
        self.assertEqual(event["msg"], "worker started")
        self.assertEqual(
            (event["component"], event["version"], event["account_id"]), ("gateway", "bfa2c21", 1)
        )

    def test_also_a_file_per_process_with_log_dir(self):
        stderr = self.setup(LOG_DIR=str(self.log_dir))
        file_text = (self.log_dir / "gateway.log").read_text(encoding="utf-8")
        self.assertEqual(file_text, stderr)
        handler = next(h for h in logging.getLogger().handlers if hasattr(h, "backupCount"))
        self.assertEqual((handler.when, handler.backupCount), ("MIDNIGHT", 14))

    def test_log_level_from_the_environment(self):
        lines = self.setup(LOG_LEVEL="debug").splitlines()
        self.assertEqual([json.loads(line)["msg"] for line in lines], ["worker started", "not shown"])

    def test_modules_imported_before_keep_logging(self):
        # poller.py creates its logger when imported, before setup_logging runs.
        from modules.channels.instagram import poller  # noqa: F401

        stderr = io.StringIO()
        with mock.patch.dict(os.environ, {"LOG_DIR": "", "LOG_LEVEL": ""}), contextlib.redirect_stderr(stderr):
            setup_logging("poller")
            get_logger("modules.channels.instagram.poller").warning("could not read conversation")
        self.assertTrue(re.search(r'"msg": "could not read conversation"', stderr.getvalue()))


if __name__ == "__main__":
    unittest.main()
