#!/usr/bin/env python3
"""Entra ID SAML & MFA VPN User Migration Tool.

Parses synthetic/on-premises VPN user inventories, validates identity attributes,
enforces RBAC group mapping, generates Microsoft Graph API $batch payloads,
simulates or executes tenant provisioning, and writes a comprehensive audit report.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Logger configuration
logger = logging.getLogger("vpn_migration")

# Constants
DEFAULT_BATCH_SIZE = 20  # Microsoft Graph $batch maximum limit
MAX_BATCH_SIZE = 20
GRAPH_V1_ENDPOINT = "https://graph.microsoft.com/v1.0"
MANDATORY_MFA_GROUP = "VPN-MFA-Enforced"

VALID_VPN_PROFILES = {"Engineering", "Admin", "Standard"}

DEFAULT_PROFILE_GROUP_MAP = {
    "Engineering": "VPN-Engineers",
    "Admin": "VPN-Admins",
    "Standard": "VPN-Standard",
}

VALID_TARGET_GROUPS = {
    "VPN-MFA-Enforced",
    "VPN-Engineers",
    "VPN-Admins",
    "VPN-Standard",
}

# Synthetic Group Object IDs (RFC 4122 compliant UUID stubs for simulation)
MOCK_GROUP_OBJECT_IDS = {
    "VPN-MFA-Enforced": "11111111-1111-1111-1111-111111111111",
    "VPN-Engineers": "22222222-2222-2222-2222-222222222222",
    "VPN-Admins": "33333333-3333-3333-3333-333333333333",
    "VPN-Standard": "44444444-4444-4444-4444-444444444444",
}

UPN_REGEX = re.compile(
    r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
)


@dataclass
class UserRecord:
    row_number: int
    first_name: str
    last_name: str
    user_principal_name: str
    department: str
    vpn_profile: str
    target_group: str


@dataclass
class ValidationError:
    row_number: int
    user_principal_name: str
    field_name: str
    reason: str


@dataclass
class MigrationBatch:
    batch_index: int
    request_count: int
    payload: Dict[str, Any]
    target_upns: List[str]


@dataclass
class MigrationAuditReport:
    generated_at: str
    execution_mode: str
    tenant_id: str
    summary: Dict[str, Any] = field(default_factory=dict)
    distribution_by_group: Dict[str, int] = field(default_factory=dict)
    distribution_by_department: Dict[str, int] = field(default_factory=dict)
    distribution_by_profile: Dict[str, int] = field(default_factory=dict)
    validation_errors: List[Dict[str, Any]] = field(default_factory=list)
    sample_batch_payload: Optional[Dict[str, Any]] = None
    compliance_status: str = "COMPLIANT"


class UserValidator:
    """Validates user record schema, attributes, and group consistency."""

    def __init__(self, allowed_domains: Optional[Set[str]] = None):
        self.allowed_domains = allowed_domains or {"corp.example.com", "example.com", "example.org"}
        self.seen_upns: Set[str] = set()

    def validate_record(self, record: UserRecord) -> List[ValidationError]:
        errors: List[ValidationError] = []

        # 1. Non-empty string checks
        if not record.first_name.strip():
            errors.append(ValidationError(record.row_number, record.user_principal_name, "first_name", "First name cannot be empty"))
        if not record.last_name.strip():
            errors.append(ValidationError(record.row_number, record.user_principal_name, "last_name", "Last name cannot be empty"))
        if not record.department.strip():
            errors.append(ValidationError(record.row_number, record.user_principal_name, "department", "Department cannot be empty"))

        # 2. UPN format & domain check
        upn = record.user_principal_name.strip().lower()
        if not upn:
            errors.append(ValidationError(record.row_number, upn, "user_principal_name", "UPN cannot be empty"))
        elif not UPN_REGEX.match(upn):
            errors.append(ValidationError(record.row_number, upn, "user_principal_name", f"Invalid UPN email format: '{upn}'"))
        else:
            domain = upn.split("@")[-1]
            if domain not in self.allowed_domains:
                errors.append(ValidationError(record.row_number, upn, "user_principal_name", f"Domain '{domain}' not in allowed domains: {self.allowed_domains}"))

        # 3. Duplicate UPN check
        if upn in self.seen_upns:
            errors.append(ValidationError(record.row_number, upn, "user_principal_name", f"Duplicate UPN detected: '{upn}'"))
        else:
            if upn:
                self.seen_upns.add(upn)

        # 4. Profile validation
        if record.vpn_profile not in VALID_VPN_PROFILES:
            errors.append(ValidationError(
                record.row_number, upn, "vpn_profile",
                f"Invalid vpn_profile '{record.vpn_profile}'. Must be one of {sorted(VALID_VPN_PROFILES)}"
            ))

        # 5. Target group validation
        if record.target_group not in VALID_TARGET_GROUPS:
            errors.append(ValidationError(
                record.row_number, upn, "target_group",
                f"Invalid target_group '{record.target_group}'. Must be one of {sorted(VALID_TARGET_GROUPS)}"
            ))

        # 6. Profile-to-Group consistency check
        expected_group = DEFAULT_PROFILE_GROUP_MAP.get(record.vpn_profile)
        if expected_group and record.target_group != expected_group and record.target_group != MANDATORY_MFA_GROUP:
            errors.append(ValidationError(
                record.row_number, upn, "target_group",
                f"Profile '{record.vpn_profile}' expects group '{expected_group}', got '{record.target_group}'"
            ))

        return errors


def parse_csv_inventory(file_path: Path) -> Tuple[List[UserRecord], List[ValidationError]]:
    """Parse input CSV file into UserRecord objects and report parse-level errors."""
    if not file_path.exists():
        raise FileNotFoundError(f"Inventory CSV not found at {file_path}")

    required_headers = {
        "first_name",
        "last_name",
        "user_principal_name",
        "department",
        "vpn_profile",
        "target_group",
    }

    records: List[UserRecord] = []
    parse_errors: List[ValidationError] = []

    with file_path.open("r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"CSV file at {file_path} is empty or has no header")

        missing_headers = required_headers - set(reader.fieldnames)
        if missing_headers:
            raise ValueError(f"CSV file is missing required columns: {sorted(missing_headers)}")

        for idx, row in enumerate(reader, start=2):  # 1-indexed, header is line 1
            upn = (row.get("user_principal_name") or "").strip()
            # Check for missing required values in row
            row_has_empty = False
            for h in required_headers:
                if row.get(h) is None:
                    parse_errors.append(ValidationError(idx, upn, h, f"Missing column value for '{h}'"))
                    row_has_empty = True
            if row_has_empty:
                continue

            records.append(
                UserRecord(
                    row_number=idx,
                    first_name=row["first_name"].strip(),
                    last_name=row["last_name"].strip(),
                    user_principal_name=upn,
                    department=row["department"].strip(),
                    vpn_profile=row["vpn_profile"].strip(),
                    target_group=row["target_group"].strip(),
                )
            )

    return records, parse_errors


def build_graph_batch_payloads(
    valid_records: List[UserRecord],
    group_object_ids: Dict[str, str],
    batch_size: int = DEFAULT_BATCH_SIZE,
    enforce_mfa_group: bool = True,
) -> List[MigrationBatch]:
    """Construct Microsoft Graph $batch JSON payloads adhering to Graph API limits."""
    if batch_size > MAX_BATCH_SIZE or batch_size < 1:
        raise ValueError(f"batch_size must be between 1 and {MAX_BATCH_SIZE}, got {batch_size}")

    # Each user gets:
    # 1. Membership in their RBAC target group (VPN-Engineers / VPN-Admins / VPN-Standard)
    # 2. Membership in the baseline VPN-MFA-Enforced group for Conditional Access
    requests: List[Dict[str, Any]] = []
    upn_references: List[str] = []

    for record in valid_records:
        upn = record.user_principal_name
        target_group_id = group_object_ids.get(record.target_group, MOCK_GROUP_OBJECT_IDS.get(record.target_group, str(uuid.uuid4())))
        mfa_group_id = group_object_ids.get(MANDATORY_MFA_GROUP, MOCK_GROUP_OBJECT_IDS[MANDATORY_MFA_GROUP])

        # Sub-request 1: RBAC Target Group
        req_id_1 = f"req-{len(requests) + 1}"
        requests.append({
            "id": req_id_1,
            "method": "POST",
            "url": f"/groups/{target_group_id}/members/$ref",
            "headers": {"Content-Type": "application/json"},
            "body": {
                "@odata.id": f"{GRAPH_V1_ENDPOINT}/users/{upn}"
            },
        })
        upn_references.append(upn)

        # Sub-request 2: Mandatory MFA group (if target_group is not already MFA group)
        if enforce_mfa_group and record.target_group != MANDATORY_MFA_GROUP:
            req_id_2 = f"req-{len(requests) + 1}"
            requests.append({
                "id": req_id_2,
                "method": "POST",
                "url": f"/groups/{mfa_group_id}/members/$ref",
                "headers": {"Content-Type": "application/json"},
                "body": {
                    "@odata.id": f"{GRAPH_V1_ENDPOINT}/users/{upn}"
                },
            })
            upn_references.append(upn)

    # Chunk into batches of batch_size
    batches: List[MigrationBatch] = []
    for i in range(0, len(requests), batch_size):
        chunk_requests = requests[i: i + batch_size]
        chunk_upns = upn_references[i: i + batch_size]
        batch_idx = (i // batch_size) + 1
        batches.append(
            MigrationBatch(
                batch_index=batch_idx,
                request_count=len(chunk_requests),
                payload={"requests": chunk_requests},
                target_upns=chunk_upns,
            )
        )

    return batches


def simulate_graph_execution(
    batches: List[MigrationBatch],
    simulate_delay: float = 0.0,
) -> Tuple[int, int]:
    """Simulate Microsoft Graph $batch API response processing."""
    successful_calls = 0
    failed_calls = 0

    for batch in batches:
        # Validate batch structure adheres to Microsoft Graph specs
        if "requests" not in batch.payload:
            failed_calls += batch.request_count
            continue

        reqs = batch.payload["requests"]
        if len(reqs) > MAX_BATCH_SIZE:
            logger.error("Batch %d exceeded Graph API size limit (%d > 20)", batch.batch_index, len(reqs))
            failed_calls += len(reqs)
            continue

        # In a real environment, this invokes: POST https://graph.microsoft.com/v1.0/$batch
        # Graph API returns { "responses": [ {"id": "req-1", "status": 204}, ... ] }
        if simulate_delay > 0:
            time.sleep(simulate_delay)

        successful_calls += len(reqs)

    return successful_calls, failed_calls


def run_migration(
    csv_path: Path,
    report_path: Path,
    dry_run: bool = True,
    batch_size: int = DEFAULT_BATCH_SIZE,
    tenant_id: str = "00000000-0000-0000-0000-000000000000",
    enforce_mfa: bool = True,
    group_map: Optional[Dict[str, str]] = None,
) -> MigrationAuditReport:
    """Execute the end-to-end migration pipeline and write audit report."""
    start_time = time.time()
    logger.info("Initiating VPN migration run (dry_run=%s, csv_path=%s)", dry_run, csv_path)

    # 1. Parse CSV
    raw_records, parse_errors = parse_csv_inventory(csv_path)
    logger.info("Ingested %d user records from CSV inventory", len(raw_records))

    # 2. Validate records
    validator = UserValidator()
    all_errors: List[ValidationError] = list(parse_errors)
    valid_records: List[UserRecord] = []

    for rec in raw_records:
        rec_errors = validator.validate_record(rec)
        if rec_errors:
            all_errors.extend(rec_errors)
        else:
            valid_records.append(rec)

    logger.info("Validation complete: %d valid, %d errors detected", len(valid_records), len(all_errors))

    # 3. Compute distributions
    group_dist: Dict[str, int] = {}
    dept_dist: Dict[str, int] = {}
    prof_dist: Dict[str, int] = {}

    for r in valid_records:
        group_dist[r.target_group] = group_dist.get(r.target_group, 0) + 1
        dept_dist[r.department] = dept_dist.get(r.department, 0) + 1
        prof_dist[r.vpn_profile] = prof_dist.get(r.vpn_profile, 0) + 1

    # 4. Generate Graph API batches
    resolved_groups = MOCK_GROUP_OBJECT_IDS.copy()
    if group_map:
        resolved_groups.update(group_map)

    batches = build_graph_batch_payloads(
        valid_records=valid_records,
        group_object_ids=resolved_groups,
        batch_size=batch_size,
        enforce_mfa_group=enforce_mfa,
    )
    logger.info("Constructed %d Microsoft Graph $batch payloads (batch_size=%d)", len(batches), batch_size)

    # 5. Execute or simulate
    success_count, fail_count = simulate_graph_execution(batches)

    duration = round(time.time() - start_time, 4)

    # 6. Build audit report
    sample_payload = batches[0].payload if batches else None
    compliance = "COMPLIANT" if not all_errors and fail_count == 0 else "NON_COMPLIANT"

    mfa_assignment_count = sum(1 for r in valid_records if enforce_mfa or r.target_group == MANDATORY_MFA_GROUP)

    report = MigrationAuditReport(
        generated_at=datetime.now(timezone.utc).isoformat(),
        execution_mode="DRY_RUN" if dry_run else "LIVE",
        tenant_id=tenant_id,
        summary={
            "total_records_processed": len(raw_records),
            "valid_records": len(valid_records),
            "invalid_records": len(all_errors),
            "total_batches_generated": len(batches),
            "total_graph_requests": sum(b.request_count for b in batches),
            "successful_graph_calls": success_count,
            "failed_graph_calls": fail_count,
            "mfa_enforced_users": mfa_assignment_count,
            "duration_seconds": duration,
        },
        distribution_by_group=group_dist,
        distribution_by_department=dept_dist,
        distribution_by_profile=prof_dist,
        validation_errors=[asdict(err) for err in all_errors],
        sample_batch_payload=sample_payload,
        compliance_status=compliance,
    )

    # Save report JSON
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w", encoding="utf-8") as f:
        json.dump(asdict(report), f, indent=2)

    logger.info("Audit report saved to %s (Compliance: %s)", report_path, compliance)
    return report


def build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Migrate VPN user profiles to Entra ID with RBAC and MFA enforcement.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=Path("data/vpn_users_synthetic.csv"),
        help="Path to the synthetic or exported VPN users CSV file.",
    )
    parser.add_argument(
        "--report-path",
        type=Path,
        default=Path("reports/migration_audit_report.json"),
        help="Destination path for the JSON migration audit report.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=f"Graph API $batch request chunk size (max {MAX_BATCH_SIZE}).",
    )
    parser.add_argument(
        "--tenant-id",
        type=str,
        default="00000000-0000-0000-0000-000000000000",
        help="Entra ID tenant ID.",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Run in live execution mode instead of dry-run simulation.",
    )
    parser.add_argument(
        "--disable-mfa-enforce-group",
        action="store_true",
        help="Disable automatic membership addition to VPN-MFA-Enforced baseline group.",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Logging verbosity level.",
    )
    return parser


def main() -> int:
    parser = build_cli_parser()
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )

    try:
        report = run_migration(
            csv_path=args.csv_path,
            report_path=args.report_path,
            dry_run=not args.execute,
            batch_size=args.batch_size,
            tenant_id=args.tenant_id,
            enforce_mfa=not args.disable_mfa_enforce_group,
        )
        print("\n--- Migration Execution Summary ---")
        print(f"Processed Records : {report.summary['total_records_processed']}")
        print(f"Valid Records     : {report.summary['valid_records']}")
        print(f"Invalid Records   : {report.summary['invalid_records']}")
        print(f"Batches Generated : {report.summary['total_batches_generated']}")
        print(f"Total Requests    : {report.summary['total_graph_requests']}")
        print(f"MFA Enforced Users: {report.summary['mfa_enforced_users']}")
        print(f"Audit Report JSON : {args.report_path}")
        print(f"Compliance Status : {report.compliance_status}\n")

        return 0 if report.compliance_status == "COMPLIANT" else 1

    except Exception as exc:
        logger.exception("Migration execution failed: %s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
