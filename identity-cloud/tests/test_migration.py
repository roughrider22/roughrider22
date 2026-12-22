"""Test suite for Entra ID VPN user migration pipeline."""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.migrate_vpn_users import (
    DEFAULT_PROFILE_GROUP_MAP,
    MANDATORY_MFA_GROUP,
    MAX_BATCH_SIZE,
    MigrationBatch,
    MigrationAuditReport,
    UserRecord,
    UserValidator,
    ValidationError,
    build_graph_batch_payloads,
    parse_csv_inventory,
    run_migration,
    simulate_graph_execution,
)


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def synthetic_csv_path(repo_root: Path) -> Path:
    return repo_root / "data" / "vpn_users_synthetic.csv"


@pytest.fixture
def temp_csv(tmp_path: Path) -> Path:
    csv_file = tmp_path / "test_users.csv"
    fieldnames = [
        "first_name",
        "last_name",
        "user_principal_name",
        "department",
        "vpn_profile",
        "target_group",
    ]
    records = [
        {
            "first_name": "Alice",
            "last_name": "Smith",
            "user_principal_name": "alice.smith@corp.example.com",
            "department": "Engineering",
            "vpn_profile": "Engineering",
            "target_group": "VPN-Engineers",
        },
        {
            "first_name": "Bob",
            "last_name": "Jones",
            "user_principal_name": "bob.jones@corp.example.com",
            "department": "IT Infrastructure",
            "vpn_profile": "Admin",
            "target_group": "VPN-Admins",
        },
        {
            "first_name": "Carol",
            "last_name": "Taylor",
            "user_principal_name": "carol.taylor@corp.example.com",
            "department": "Sales",
            "vpn_profile": "Standard",
            "target_group": "VPN-Standard",
        },
    ]
    with csv_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)
    return csv_file


# =============================================================================
# 1. CSV Parsing Tests
# =============================================================================
class TestCSVParsing:
    def test_parse_synthetic_csv_success(self, synthetic_csv_path: Path):
        assert synthetic_csv_path.exists(), "Synthetic CSV must exist"
        records, errors = parse_csv_inventory(synthetic_csv_path)
        assert len(records) == 500
        assert len(errors) == 0
        assert records[0].row_number == 2
        assert records[-1].row_number == 501

    def test_parse_csv_file_not_found(self, tmp_path: Path):
        missing = tmp_path / "non_existent.csv"
        with pytest.raises(FileNotFoundError):
            parse_csv_inventory(missing)

    def test_parse_csv_missing_headers(self, tmp_path: Path):
        bad_csv = tmp_path / "missing_header.csv"
        bad_csv.write_text("first_name,last_name,department\nJohn,Doe,Engineering\n")
        with pytest.raises(ValueError, match="missing required columns"):
            parse_csv_inventory(bad_csv)

    def test_parse_csv_empty_file(self, tmp_path: Path):
        empty_csv = tmp_path / "empty.csv"
        empty_csv.write_text("")
        with pytest.raises(ValueError, match="empty or has no header"):
            parse_csv_inventory(empty_csv)

    def test_parse_csv_malformed_row(self, tmp_path: Path):
        malformed = tmp_path / "malformed.csv"
        content = (
            "first_name,last_name,user_principal_name,department,vpn_profile,target_group\n"
            "John,Doe,john.doe@corp.example.com,Engineering,Engineering\n"  # missing target_group column
        )
        malformed.write_text(content)
        records, errors = parse_csv_inventory(malformed)
        assert len(records) == 0
        assert len(errors) == 1
        assert errors[0].field_name == "target_group"


# =============================================================================
# 2. Attribute Validation Tests
# =============================================================================
class TestUserValidation:
    def test_validate_valid_user(self):
        validator = UserValidator()
        rec = UserRecord(
            row_number=2,
            first_name="Alice",
            last_name="Stone",
            user_principal_name="alice.stone@corp.example.com",
            department="Engineering",
            vpn_profile="Engineering",
            target_group="VPN-Engineers",
        )
        errors = validator.validate_record(rec)
        assert len(errors) == 0

    def test_validate_empty_names(self):
        validator = UserValidator()
        rec = UserRecord(
            row_number=2,
            first_name="",
            last_name=" ",
            user_principal_name="user@corp.example.com",
            department="Engineering",
            vpn_profile="Engineering",
            target_group="VPN-Engineers",
        )
        errors = validator.validate_record(rec)
        fields = [e.field_name for e in errors]
        assert "first_name" in fields
        assert "last_name" in fields

    def test_validate_invalid_upn_formats(self):
        validator = UserValidator()
        invalid_upns = [
            "missing-at-sign.com",
            "@corp.example.com",
            "spaces in email@corp.example.com",
            "user@",
        ]
        for upn in invalid_upns:
            rec = UserRecord(
                row_number=2,
                first_name="Jane",
                last_name="Doe",
                user_principal_name=upn,
                department="Engineering",
                vpn_profile="Engineering",
                target_group="VPN-Engineers",
            )
            errors = validator.validate_record(rec)
            assert any(e.field_name == "user_principal_name" for e in errors), f"Failed to reject UPN: {upn}"

    def test_validate_unapproved_domain(self):
        validator = UserValidator(allowed_domains={"corp.example.com"})
        rec = UserRecord(
            row_number=2,
            first_name="Jane",
            last_name="Doe",
            user_principal_name="jane.doe@unauthorized.net",
            department="Engineering",
            vpn_profile="Engineering",
            target_group="VPN-Engineers",
        )
        errors = validator.validate_record(rec)
        assert any("not in allowed domains" in e.reason for e in errors)

    def test_validate_duplicate_upn_detection(self):
        validator = UserValidator()
        rec1 = UserRecord(
            row_number=2,
            first_name="John",
            last_name="Doe",
            user_principal_name="john.doe@corp.example.com",
            department="Engineering",
            vpn_profile="Engineering",
            target_group="VPN-Engineers",
        )
        rec2 = UserRecord(
            row_number=3,
            first_name="Johnny",
            last_name="Doe",
            user_principal_name="john.doe@corp.example.com",
            department="Sales",
            vpn_profile="Standard",
            target_group="VPN-Standard",
        )
        assert len(validator.validate_record(rec1)) == 0
        err2 = validator.validate_record(rec2)
        assert len(err2) == 1
        assert "Duplicate UPN" in err2[0].reason

    def test_validate_invalid_vpn_profile(self):
        validator = UserValidator()
        rec = UserRecord(
            row_number=2,
            first_name="Alex",
            last_name="Ray",
            user_principal_name="alex.ray@corp.example.com",
            department="Engineering",
            vpn_profile="SuperAdmin",  # Invalid profile
            target_group="VPN-Admins",
        )
        errors = validator.validate_record(rec)
        assert any(e.field_name == "vpn_profile" for e in errors)

    def test_validate_profile_group_mismatch(self):
        validator = UserValidator()
        rec = UserRecord(
            row_number=2,
            first_name="Alex",
            last_name="Ray",
            user_principal_name="alex.ray@corp.example.com",
            department="Engineering",
            vpn_profile="Engineering",
            target_group="VPN-Admins",  # Mismatch: Engineering should map to VPN-Engineers
        )
        errors = validator.validate_record(rec)
        assert any("expects group 'VPN-Engineers'" in e.reason for e in errors)


# =============================================================================
# 3. Group Mapping Tests
# =============================================================================
class TestGroupMappings:
    def test_profile_to_group_mappings(self):
        assert DEFAULT_PROFILE_GROUP_MAP["Engineering"] == "VPN-Engineers"
        assert DEFAULT_PROFILE_GROUP_MAP["Admin"] == "VPN-Admins"
        assert DEFAULT_PROFILE_GROUP_MAP["Standard"] == "VPN-Standard"

    def test_synthetic_dataset_mapping_integrity(self, synthetic_csv_path: Path):
        records, errors = parse_csv_inventory(synthetic_csv_path)
        assert len(errors) == 0
        validator = UserValidator()
        for r in records:
            errs = validator.validate_record(r)
            assert not errs, f"Record {r.user_principal_name} failed validation: {errs}"


# =============================================================================
# 4. Graph API Batching Tests
# =============================================================================
class TestGraphBatching:
    def test_batch_chunking_size(self):
        users = [
            UserRecord(
                row_number=i + 1,
                first_name=f"User{i}",
                last_name="Test",
                user_principal_name=f"user{i}@corp.example.com",
                department="Sales",
                vpn_profile="Standard",
                target_group="VPN-Standard",
            )
            for i in range(15)  # 15 users * 2 requests (Standard + MFA) = 30 requests
        ]
        # With batch_size=20, should produce 2 batches (20 requests, 10 requests)
        batches = build_graph_batch_payloads(users, {}, batch_size=20, enforce_mfa_group=True)
        assert len(batches) == 2
        assert batches[0].request_count == 20
        assert batches[1].request_count == 10

    def test_batch_boundary_exactly_20(self):
        users = [
            UserRecord(
                row_number=i + 1,
                first_name=f"User{i}",
                last_name="Test",
                user_principal_name=f"user{i}@corp.example.com",
                department="Sales",
                vpn_profile="Standard",
                target_group="VPN-Standard",
            )
            for i in range(10)  # 10 users * 2 requests = 20 requests
        ]
        batches = build_graph_batch_payloads(users, {}, batch_size=20, enforce_mfa_group=True)
        assert len(batches) == 1
        assert batches[0].request_count == 20

    def test_batch_size_validation_error(self):
        with pytest.raises(ValueError, match=f"between 1 and {MAX_BATCH_SIZE}"):
            build_graph_batch_payloads([], {}, batch_size=21)

        with pytest.raises(ValueError, match=f"between 1 and {MAX_BATCH_SIZE}"):
            build_graph_batch_payloads([], {}, batch_size=0)

    def test_batch_payload_structure(self, temp_csv: Path):
        records, _ = parse_csv_inventory(temp_csv)
        group_ids = {
            "VPN-MFA-Enforced": "11111111-1111-1111-1111-111111111111",
            "VPN-Engineers": "22222222-2222-2222-2222-222222222222",
            "VPN-Admins": "33333333-3333-3333-3333-333333333333",
            "VPN-Standard": "44444444-4444-4444-4444-444444444444",
        }
        batches = build_graph_batch_payloads(records, group_ids, batch_size=20, enforce_mfa_group=True)
        assert len(batches) == 1
        # 3 users * 2 requests each = 6 requests
        payload = batches[0].payload
        assert "requests" in payload
        assert len(payload["requests"]) == 6

        req1 = payload["requests"][0]
        assert req1["id"] == "req-1"
        assert req1["method"] == "POST"
        assert "/groups/22222222-2222-2222-2222-222222222222/members/$ref" in req1["url"]
        assert req1["body"]["@odata.id"] == "https://graph.microsoft.com/v1.0/users/alice.smith@corp.example.com"

        req2 = payload["requests"][1]
        assert req2["id"] == "req-2"
        assert "/groups/11111111-1111-1111-1111-111111111111/members/$ref" in req2["url"]
        assert req2["body"]["@odata.id"] == "https://graph.microsoft.com/v1.0/users/alice.smith@corp.example.com"

    def test_simulation_execution(self):
        users = [
            UserRecord(
                row_number=1,
                first_name="Sam",
                last_name="Test",
                user_principal_name="sam@corp.example.com",
                department="Sales",
                vpn_profile="Standard",
                target_group="VPN-Standard",
            )
        ]
        batches = build_graph_batch_payloads(users, {}, batch_size=20, enforce_mfa_group=True)
        success, failed = simulate_graph_execution(batches)
        assert success == 2
        assert failed == 0


# =============================================================================
# 5. Dry-Run Migration & Audit Report Tests
# =============================================================================
class TestDryRunMigration:
    def test_synthetic_full_dry_run_migration(self, synthetic_csv_path: Path, tmp_path: Path):
        report_path = tmp_path / "audit_report.json"
        report = run_migration(
            csv_path=synthetic_csv_path,
            report_path=report_path,
            dry_run=True,
            batch_size=20,
            enforce_mfa=True,
        )

        assert report.compliance_status == "COMPLIANT"
        assert report.summary["total_records_processed"] == 500
        assert report.summary["valid_records"] == 500
        assert report.summary["invalid_records"] == 0
        assert report.summary["total_batches_generated"] == 50
        assert report.summary["total_graph_requests"] == 1000
        assert report.summary["mfa_enforced_users"] == 500

        # Verify audit report file existence and json schema
        assert report_path.exists()
        with report_path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["execution_mode"] == "DRY_RUN"
        assert data["compliance_status"] == "COMPLIANT"
        assert "VPN-Engineers" in data["distribution_by_group"]
        assert "VPN-Admins" in data["distribution_by_group"]
        assert "VPN-Standard" in data["distribution_by_group"]

    def test_migration_with_errors_flags_non_compliant(self, tmp_path: Path):
        dirty_csv = tmp_path / "dirty.csv"
        dirty_csv.write_text(
            "first_name,last_name,user_principal_name,department,vpn_profile,target_group\n"
            "Valid,User,valid.user@corp.example.com,Sales,Standard,VPN-Standard\n"
            "Bad,User,invalid-email,Engineering,Engineering,VPN-Engineers\n"
            "Wrong,Group,wrong.group@corp.example.com,Engineering,Engineering,VPN-Admins\n"
        )
        report_path = tmp_path / "dirty_report.json"
        report = run_migration(
            csv_path=dirty_csv,
            report_path=report_path,
            dry_run=True,
        )
        assert report.compliance_status == "NON_COMPLIANT"
        assert report.summary["valid_records"] == 1
        assert report.summary["invalid_records"] == 2
        assert len(report.validation_errors) == 2

    def test_migration_disable_mfa_group(self, temp_csv: Path, tmp_path: Path):
        report_path = tmp_path / "no_mfa_report.json"
        report = run_migration(
            csv_path=temp_csv,
            report_path=report_path,
            dry_run=True,
            enforce_mfa=False,
        )
        # 3 users without mandatory second request = 3 total graph requests
        assert report.summary["total_graph_requests"] == 3


# =============================================================================
# 6. CLI Execution Tests
# =============================================================================
class TestCLIExecution:
    def test_cli_dry_run_success(self, repo_root: Path, tmp_path: Path):
        script_path = repo_root / "scripts" / "migrate_vpn_users.py"
        csv_path = repo_root / "data" / "vpn_users_synthetic.csv"
        report_path = tmp_path / "cli_audit.json"

        cmd = [
            sys.executable,
            str(script_path),
            "--csv-path", str(csv_path),
            "--report-path", str(report_path),
            "--batch-size", "20",
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert result.returncode == 0
        assert "Compliance Status : COMPLIANT" in result.stdout
        assert report_path.exists()

    def test_cli_invalid_file_exit_code(self, repo_root: Path, tmp_path: Path):
        script_path = repo_root / "scripts" / "migrate_vpn_users.py"
        bad_path = tmp_path / "nonexistent.csv"

        cmd = [
            sys.executable,
            str(script_path),
            "--csv-path", str(bad_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert result.returncode == 2


def test_no_live_reports(tmp_path, synthetic_csv_path, repo_root):
    report = tmp_path / "result.json"
    with pytest.raises(ValueError, match="dry-run"):
        run_migration(synthetic_csv_path, report, dry_run=False)
    result = subprocess.run([sys.executable, str(repo_root / "scripts/migrate_vpn_users.py"),
                             "--csv-path", str(synthetic_csv_path), "--report-path", str(report),
                             "--execute"], capture_output=True, text=True)
    assert result.returncode == 2 and "--execute" in result.stderr
    assert not report.exists()
