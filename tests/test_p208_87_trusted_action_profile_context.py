"""P208.87 trusted runtime assistant identity propagation regressions."""
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest import mock

from core.action_loader import ActionRecord, ActionRegistry, _call_handler
from core.plugin_loader import PluginRecord, PluginRegistry, _call_run
from core.runtime_identity import runtime_profile_id


class TrustedActionProfileContextTests(unittest.TestCase):
    def test_action_receives_runtime_profile_id_not_model_parameter(self):
        seen = {}

        def handler(parameters, profile_id=None):
            seen["profile_id"] = profile_id
            seen["model_argument"] = parameters.get("profile_id")
            return "ok"

        result = _call_handler(
            handler,
            {"profile_id": "attacker-controlled"},
            {"profile_id": "jarvis"},
        )
        self.assertEqual(result, "ok")
        self.assertEqual(seen, {
            "profile_id": "jarvis",
            "model_argument": "attacker-controlled",
        })

    def test_action_with_legacy_signature_remains_compatible(self):
        def legacy_handler(parameters):
            return parameters["value"]

        self.assertEqual(_call_handler(
            legacy_handler, {"value": "legacy"}, {"profile_id": "jarvis"}
        ), "legacy")

    def test_action_with_kwargs_receives_profile_context(self):
        seen = {}

        def handler(parameters, **kwargs):
            seen.update(kwargs)
            return "ok"

        _call_handler(handler, {}, {
            "player": "ui",
            "session_memory": None,
            "profile_id": "edith",
        })
        self.assertEqual(seen["profile_id"], "edith")
        self.assertEqual(seen["player"], "ui")

    def test_plugin_receives_profile_id_separately_from_parameters(self):
        seen = {}

        def plugin(parameters, profile_id=None):
            seen["profile_id"] = profile_id
            seen["argument"] = parameters.get("profile_id")
            return "ok"

        result = _call_run(
            plugin,
            {"profile_id": "untrusted"},
            player=None,
            session_memory=None,
            profile_id="alfred",
        )
        self.assertEqual(result, "ok")
        self.assertEqual(seen, {
            "profile_id": "alfred",
            "argument": "untrusted",
        })

    def test_plugin_with_legacy_signature_remains_compatible(self):
        def legacy_plugin(parameters):
            return parameters["value"]

        self.assertEqual(_call_run(
            legacy_plugin, {"value": "legacy"}, None, None
        ), "legacy")

    def test_plugin_kwargs_receives_trusted_profile_context(self):
        seen = {}

        def plugin(parameters, **kwargs):
            seen.update(kwargs)
            return "ok"

        _call_run(plugin, {}, None, None, profile_id="jarvis")
        self.assertEqual(seen["profile_id"], "jarvis")

    def test_action_registry_run_forwards_profile_context(self):
        seen = {}

        def handler(parameters, profile_id=None):
            seen["profile_id"] = profile_id
            return "registry-ok"

        registry = ActionRegistry(
            {"read_resource": ActionRecord(
                name="read_resource", handler=handler, valid=True
            )},
            logger=lambda _message: None,
        )
        result = registry.run(
            "read_resource", {"resource": "report.txt"},
            {"profile_id": "jarvis"},
        )
        self.assertEqual(result, "registry-ok")
        self.assertEqual(seen["profile_id"], "jarvis")

    def test_plugin_registry_run_forwards_profile_context(self):
        seen = {}

        def plugin(parameters, profile_id=None):
            seen["profile_id"] = profile_id
            return "plugin-registry-ok"

        registry = PluginRegistry(
            {"inspect_resource": PluginRecord(
                name="inspect_resource", run=plugin, valid=True
            )},
            logger=lambda _message: None,
        )
        with mock.patch("core.plugin_loader.get_plugin_enabled", return_value=True):
            result = registry.run(
                "inspect_resource", {"resource": "report.txt"},
                profile_id="edith",
            )
        self.assertEqual(result, "plugin-registry-ok")
        self.assertEqual(seen["profile_id"], "edith")

    def test_runtime_profile_id_is_process_owned_and_validated(self):
        with mock.patch(
            "core.runtime_identity.runtime_profile",
            return_value=SimpleNamespace(id="edith"),
        ):
            self.assertEqual(runtime_profile_id(), "edith")

        for invalid in (None, "", "   ", 42):
            with self.subTest(invalid=invalid):
                with mock.patch(
                    "core.runtime_identity.runtime_profile",
                    return_value=SimpleNamespace(id=invalid),
                ):
                    with self.assertRaises(ValueError):
                        runtime_profile_id()

    def test_main_dispatch_uses_runtime_identity_for_both_paths(self):
        source = (
            Path(__file__).resolve().parents[1] / "app" / "main.py"
        ).read_text(encoding="utf-8")
        self.assertIn("def _trusted_profile_id():", source)
        self.assertIn('{"player": self.ui, "profile_id": profile_id}', source)
        self.assertIn('"profile_id": _trusted_profile_id()', source)
        self.assertIn("profile_id=profile_id", source)
        self.assertIn("profile_id=_trusted_profile_id()", source)


if __name__ == "__main__":
    unittest.main()
