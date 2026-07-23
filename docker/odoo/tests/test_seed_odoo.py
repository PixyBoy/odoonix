import json
import socket
import unittest
from unittest import mock

from docker.odoo.seed_odoo import (
    AuthenticationRejectedError,
    BusinessRuleError,
    ExternalIdRegistry,
    OdooSeeder,
    OdooXmlRpcClient,
    SeedError,
    SeedSettings,
    SeedSummary,
    SeedVerificationError,
    TransientRpcError,
)


class FakeCommon:
    def __init__(self, uid=2):
        self.uid = uid
        self.calls = 0

    def authenticate(self, *_args):
        self.calls += 1
        return self.uid


class FakeObject:
    def __init__(self):
        self.calls = []
        self.responses = {}

    def execute_kw(self, _db, _uid, _password, model, method, args, kwargs):
        self.calls.append((model, method, args, kwargs))
        response = self.responses.get((model, method))
        if isinstance(response, Exception):
            raise response
        if callable(response):
            return response(args, kwargs)
        return response


class SettingsTests(unittest.TestCase):
    def test_valid_env_config(self):
        settings = SeedSettings.from_env(
            {
                "ODOO_URL": "http://odoo:8069",
                "ODOO_DATABASE": "odoo",
                "ODOO_ADMIN_LOGIN": "admin",
                "ODOO_ADMIN_PASSWORD": "secret",
                "ODOO_SEED_NAMESPACE": "seed",
                "ODOO_SEED_RETRY_ATTEMPTS": "3",
                "ODOO_SEED_RETRY_BASE_DELAY_SECONDS": "0.5",
            }
        )
        self.assertEqual(settings.retry_attempts, 3)
        self.assertEqual(settings.retry_base_delay_seconds, 0.5)

    def test_missing_required_configuration(self):
        with self.assertRaises(SeedError):
            SeedSettings.from_env({"ODOO_URL": "", "ODOO_ADMIN_PASSWORD": "x"})

    def test_invalid_retry_attempts(self):
        with self.assertRaises(SeedError):
            SeedSettings.from_env({"ODOO_SEED_RETRY_ATTEMPTS": "0"})

    def test_invalid_retry_delay(self):
        with self.assertRaises(SeedError):
            SeedSettings.from_env({"ODOO_SEED_RETRY_BASE_DELAY_SECONDS": "0"})

    def test_sanitized_configuration_output(self):
        settings = SeedSettings.from_env({"ODOO_ADMIN_PASSWORD": "secret"})
        self.assertEqual(settings.sanitized()["password"], "***")
        self.assertNotIn("secret", json.dumps(settings.sanitized()))


class AuthenticationTests(unittest.TestCase):
    def test_successful_authentication(self):
        settings = SeedSettings.from_env({"ODOO_ADMIN_PASSWORD": "secret"})
        client = OdooXmlRpcClient(settings, FakeCommon(7), FakeObject())
        self.assertEqual(client.authenticate(), 7)

    def test_rejected_authentication(self):
        settings = SeedSettings.from_env({"ODOO_ADMIN_PASSWORD": "secret"})
        client = OdooXmlRpcClient(settings, FakeCommon(False), FakeObject())
        with self.assertRaises(AuthenticationRejectedError):
            client.authenticate()

    def test_missing_user_id(self):
        settings = SeedSettings.from_env({"ODOO_ADMIN_PASSWORD": "secret"})
        client = OdooXmlRpcClient(settings, FakeCommon(None), FakeObject())
        with self.assertRaises(AuthenticationRejectedError):
            client.authenticate()

    def test_credentials_are_absent_from_errors(self):
        settings = SeedSettings.from_env(
            {"ODOO_URL": "http://odoo:8069", "ODOO_ADMIN_PASSWORD": "secret"}
        )
        client = OdooXmlRpcClient(settings, FakeCommon(2), FakeObject())
        self.assertNotIn("secret", client._sanitize("secret failed"))


class ExternalIdentifierTests(unittest.TestCase):
    def setUp(self):
        self.settings = SeedSettings.from_env({"ODOO_ADMIN_PASSWORD": "secret"})
        self.object = FakeObject()
        self.client = OdooXmlRpcClient(self.settings, FakeCommon(2), self.object)
        self.client.uid = 2
        self.registry = ExternalIdRegistry(self.client, "seed")

    def test_resolve_existing_external_identifier(self):
        self.object.responses[("ir.model.data", "search_read")] = [
            {"id": 1, "model": "res.partner", "res_id": 10}
        ]
        self.object.responses[("res.partner", "search_count")] = 1
        self.assertEqual(self.registry.resolve("seed.contact_001", "res.partner"), 10)

    def test_detect_missing_external_identifier(self):
        self.object.responses[("ir.model.data", "search_read")] = []
        self.assertIsNone(self.registry.resolve("seed.contact_001", "res.partner"))

    def test_register_new_external_identifier(self):
        self.object.responses[("ir.model.data", "search_read")] = []
        self.object.responses[("ir.model.data", "create")] = 55
        self.assertEqual(
            self.registry.register("seed.contact_001", "res.partner", 10), 55
        )

    def test_reject_wrong_model(self):
        self.object.responses[("ir.model.data", "search_read")] = [
            {"id": 1, "model": "product.product", "res_id": 10}
        ]
        with self.assertRaises(SeedVerificationError):
            self.registry.resolve("seed.contact_001", "res.partner")

    def test_detect_broken_external_identifier(self):
        self.object.responses[("ir.model.data", "search_read")] = [
            {"id": 1, "model": "res.partner", "res_id": 10}
        ]
        self.object.responses[("res.partner", "search_count")] = 0
        with self.assertRaises(SeedVerificationError):
            self.registry.resolve("seed.contact_001", "res.partner")

    def test_reject_malformed_external_identifier(self):
        with self.assertRaises(SeedVerificationError):
            self.registry.parse("bad")


class CreateOrUpdateTests(unittest.TestCase):
    def setUp(self):
        self.client = mock.Mock()
        self.registry = mock.Mock()
        self.seeder = OdooSeeder(self.client, self.registry, "seed")

    def test_create_missing_record(self):
        self.registry.resolve.return_value = None
        self.client.execute_kw.return_value = 10
        record_id, status = self.seeder.create_or_update(
            "seed.contact_001", "res.partner", {"name": "A"}, ["name"]
        )
        self.assertEqual((record_id, status), (10, "created"))
        self.registry.register.assert_called_once()

    def test_update_changed_record(self):
        self.registry.resolve.return_value = 10
        self.seeder.read_one = mock.Mock(return_value={"name": "Old"})
        record_id, status = self.seeder.create_or_update(
            "seed.contact_001", "res.partner", {"name": "New"}, ["name"]
        )
        self.assertEqual((record_id, status), (10, "updated"))
        self.client.execute_kw.assert_called_with(
            "res.partner", "write", [[10], {"name": "New"}]
        )

    def test_leave_matching_record_unchanged(self):
        self.registry.resolve.return_value = 10
        self.seeder.read_one = mock.Mock(return_value={"name": "A"})
        _record_id, status = self.seeder.create_or_update(
            "seed.contact_001", "res.partner", {"name": "A"}, ["name"]
        )
        self.assertEqual(status, "unchanged")
        self.client.execute_kw.assert_not_called()

    def test_cleanup_new_record_when_external_id_registration_fails(self):
        self.registry.resolve.return_value = None
        self.client.execute_kw.return_value = 10
        self.registry.register.side_effect = SeedVerificationError("bad")
        with self.assertRaises(SeedVerificationError):
            self.seeder.create_or_update(
                "seed.contact_001", "res.partner", {"name": "A"}, ["name"]
            )
        self.client.execute_kw.assert_any_call("res.partner", "unlink", [[10]])

    def test_do_not_delete_pre_existing_record_on_failure(self):
        self.registry.resolve.return_value = 10
        self.seeder.read_one = mock.Mock(side_effect=SeedVerificationError("bad"))
        with self.assertRaises(SeedVerificationError):
            self.seeder.create_or_update(
                "seed.contact_001", "res.partner", {"name": "A"}, ["name"]
            )
        self.client.execute_kw.assert_not_called()


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.client = mock.Mock()
        self.seeder = OdooSeeder(self.client, mock.Mock(), "seed")

    def test_keep_draft_order_unchanged(self):
        self.seeder.read_one = mock.Mock(return_value={"state": "draft"})
        self.assertEqual(self.seeder.apply_order_state(1, "draft"), "unchanged")

    def test_confirm_draft_order(self):
        self.seeder.read_one = mock.Mock(return_value={"state": "draft"})
        self.assertEqual(self.seeder.apply_order_state(1, "sale"), "updated")
        self.client.execute_kw.assert_called_with("sale.order", "action_confirm", [[1]])

    def test_do_not_reconfirm_confirmed_order(self):
        self.seeder.read_one = mock.Mock(return_value={"state": "sale"})
        self.assertEqual(self.seeder.apply_order_state(1, "sale"), "unchanged")

    def test_cancel_eligible_order(self):
        self.seeder.read_one = mock.Mock(return_value={"state": "draft"})
        self.assertEqual(self.seeder.apply_order_state(1, "cancel"), "updated")
        self.client.execute_kw.assert_called_with("sale.order", "action_cancel", [[1]])

    def test_do_not_recancel_cancelled_order(self):
        self.seeder.read_one = mock.Mock(return_value={"state": "cancel"})
        self.assertEqual(self.seeder.apply_order_state(1, "cancel"), "unchanged")

    def test_reject_unsupported_state_transition(self):
        self.seeder.read_one = mock.Mock(return_value={"state": "sale"})
        with self.assertRaises(BusinessRuleError):
            self.seeder.apply_order_state(1, "draft")


class RetryTests(unittest.TestCase):
    def test_retry_transient_connection_failure(self):
        settings = SeedSettings.from_env(
            {
                "ODOO_ADMIN_PASSWORD": "secret",
                "ODOO_SEED_RETRY_BASE_DELAY_SECONDS": "0.01",
            }
        )
        client = OdooXmlRpcClient(settings, FakeCommon(2), FakeObject())
        calls = {"count": 0}

        def flaky():
            calls["count"] += 1
            if calls["count"] == 1:
                raise ConnectionRefusedError("connection refused")
            return "ok"

        with mock.patch("time.sleep"):
            self.assertEqual(client._with_retries(flaky), "ok")
        self.assertEqual(calls["count"], 2)

    def test_stop_after_configured_attempts(self):
        settings = SeedSettings.from_env(
            {
                "ODOO_ADMIN_PASSWORD": "secret",
                "ODOO_SEED_RETRY_ATTEMPTS": "2",
                "ODOO_SEED_RETRY_BASE_DELAY_SECONDS": "0.01",
            }
        )
        client = OdooXmlRpcClient(settings, FakeCommon(2), FakeObject())
        with mock.patch("time.sleep"), self.assertRaises(TransientRpcError):
            client._with_retries(
                lambda: (_ for _ in ()).throw(socket.timeout("timeout"))
            )

    def test_do_not_retry_authentication_failure(self):
        settings = SeedSettings.from_env({"ODOO_ADMIN_PASSWORD": "secret"})
        client = OdooXmlRpcClient(settings, FakeCommon(False), FakeObject())
        with self.assertRaises(AuthenticationRejectedError):
            client.authenticate()

    def test_do_not_retry_business_validation_failure(self):
        settings = SeedSettings.from_env({"ODOO_ADMIN_PASSWORD": "secret"})
        client = OdooXmlRpcClient(settings, FakeCommon(2), FakeObject())
        with self.assertRaises(BusinessRuleError):
            client._with_retries(lambda: (_ for _ in ()).throw(ValueError("bad")))


class SummaryTests(unittest.TestCase):
    def test_summary_counts_and_json(self):
        summary = SeedSummary()
        summary.record("contacts", "created")
        summary.record("contacts", "updated")
        summary.record("contacts", "unchanged")
        summary.record("contacts", "failed", "bad")
        data = json.loads(summary.to_json())
        self.assertEqual(data["overall"]["created"], 1)
        self.assertEqual(data["overall"]["updated"], 1)
        self.assertEqual(data["overall"]["unchanged"], 1)
        self.assertEqual(data["overall"]["failed"], 1)


if __name__ == "__main__":
    unittest.main()
