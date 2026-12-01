# Entra ID SAML and MFA VPN Migration

Automated migration of 500 enterprise VPN users to Microsoft Entra ID with SAML 2.0 authentication, Conditional Access Multi-Factor Authentication (MFA), and Role-Based Access Control (RBAC).

## Problem Statement

Legacy VPN appliances rely on local database accounts and static LDAP directory binds. This pattern causes three core security vulnerabilities:
1. **Absence of Centralized MFA:** Remote access credentials lack adaptive MFA challenges.
2. **Coarse Access Boundaries:** VPN users receive excessive subnet access without department-level RBAC enforcement.
3. **High Operational Overhead:** Manual provisioning creates orphan accounts and security group drift.

This repository resolves these gaps by implementing:
- Infrastructure as Code (Terraform) to provision Entra ID security groups, enterprise SAML applications, and Conditional Access policies.
- A validated Python migration engine that processes 500 user identities, validates schema integrity, enforces profile-to-group mappings, and executes Microsoft Graph API `$batch` payloads.

## Architecture

```text
+------------------------------------------------------------------------+
|                          On-Premises / Source                          |
|  +------------------------------------------------------------------+  |
|  | data/vpn_users_synthetic.csv (500 Records, RFC 2606 Compliant)   |  |
|  +---------------------------------+--------------------------------+  |
+------------------------------------|-----------------------------------+
                                     |
                                     v
+------------------------------------------------------------------------+
|                   Migration Engine (scripts/migrate_vpn_users.py)      |
|  1. Ingest & Validate Schema (UPN format, Department, Profile)         |
|  2. Enforce RBAC Role Mapping (Admins, Engineers, Standard)            |
|  3. Construct Microsoft Graph $batch Payloads (20 items/batch limit)   |
|  4. Generate Compliance Audit Report (reports/audit_report.json)       |
+------------------------------------+-----------------------------------+
                                     |
                                     v
+------------------------------------------------------------------------+
|                     Microsoft Entra ID (Azure AD)                      |
|                                                                        |
|  +------------------------------------------------------------------+  |
|  | Enterprise Application: SAML 2.0 Gateway SSO                     |  |
|  | - Entity ID: https://vpn.corp.example.com/saml/metadata          |  |
|  | - ACS URL:   https://vpn.corp.example.com/saml/acs               |  |
|  | - App Roles: vpn.admin | vpn.engineer | vpn.user                 |  |
|  +------------------------------------------------------------------+  |
|                                    ^                                   |
|                                    | App Role Assignments              |
|  +---------------------------------+--------------------------------+  |
|  | Security Groups:                                                 |  |
|  | - VPN-Admins       -> vpn.admin role                             |  |
|  | - VPN-Engineers    -> vpn.engineer role                          |  |
|  | - VPN-Standard     -> vpn.user role                              |  |
|  | - VPN-MFA-Enforced -> Mandatory Scope for Conditional Access     |  |
|  +---------------------------------+--------------------------------+  |
|                                    |                                   |
|                                    v                                   |
|  +------------------------------------------------------------------+  |
|  | Conditional Access Policy: "CA-VPN-Gateway-Require-MFA"          |  |
|  | - Target App: Enterprise VPN Application                         |  |
|  | - Target Users: Group "VPN-MFA-Enforced"                         |  |
|  | - Grant Control: Require MFA (operator: OR)                      |  |
|  +------------------------------------------------------------------+  |
+------------------------------------------------------------------------+
```

## Repository Structure

```text
identity-cloud/
├── data/
│   └── vpn_users_synthetic.csv      # 500 synthetic RFC 2606 user records
├── reports/
│   └── migration_audit_report.json  # Compliance and migration execution audit
├── scripts/
│   ├── generate_synthetic_data.py   # Deterministic synthetic data generator
│   └── migrate_vpn_users.py         # Production migration engine and CLI
├── terraform/
│   ├── main.tf                      # Groups, Enterprise App, App Roles, CA Policy
│   ├── outputs.tf                   # Object IDs, Application IDs, Metadata URLs
│   ├── terraform.tfvars.example     # Configuration parameter examples
│   └── variables.tf                 # Input variable definitions and validation
├── tests/
│   ├── conftest.py                  # Pytest configuration and sys.path setup
│   └── test_migration.py            # 24 automated unit and integration tests
├── .gitignore                       # Python and Terraform artifact exclusions
├── .gitleaks.toml                   # Gitleaks secret scanning rules and allowlists
├── LICENSE                          # MIT License
├── pyproject.toml                   # Python packaging and pytest configuration
└── README.md                        # Technical documentation
```

## Step-by-Step Lab Reproduction

### 1. Prerequisites

- Python 3.9 or higher.
- Terraform 1.5.0 or higher.
- `azuread` Terraform provider access (or dry-run simulation mode).

### 2. Deploy Entra ID Infrastructure (Terraform)

Navigate to the `terraform/` directory:

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
```

Initialize provider plugins and inspect the deployment plan:

```bash
terraform init
terraform plan
```

Apply the configuration to provision the groups, enterprise application, and Conditional Access policy:

```bash
terraform apply -auto-approve
```

### 3. Execute the VPN User Migration

Execute the migration script in dry-run simulation mode:

```bash
python3 scripts/migrate_vpn_users.py \
  --csv-path data/vpn_users_synthetic.csv \
  --report-path reports/migration_audit_report.json \
  --batch-size 20
```

To execute against a live Entra ID tenant with service principal credentials:

```bash
python3 scripts/migrate_vpn_users.py \
  --csv-path data/vpn_users_synthetic.csv \
  --report-path reports/migration_audit_report.json \
  --batch-size 20 \
  --execute \
  --tenant-id "<YOUR-TENANT-ID>"
```

### 4. Review the Audit Report

Inspect the generated JSON audit report:

```bash
cat reports/migration_audit_report.json
```

Key verification fields:
- `summary.valid_records`: Confirms valid records (500).
- `summary.total_batches_generated`: Confirms batch chunking count (50 batches).
- `summary.mfa_enforced_users`: Confirms all accounts receive the MFA baseline group assignment.
- `compliance_status`: Returns `COMPLIANT`.

## Verification and Testing

Execute the automated test suite:

```bash
pytest tests/ -v
```

The test suite validates:
- **CSV Ingestion:** Header completeness, empty-file detection, missing field handling.
- **Attribute Validation:** UPN RFC compliance, domain whitelisting, duplicate detection.
- **RBAC Role Mapping:** Profile-to-group mapping integrity across all departments.
- **Graph API Batching:** 20-item chunk boundaries, JSON `$batch` request formats.
- **Dry-Run & CLI:** End-to-end execution, audit report generation, and CLI exit codes.

## Security & Compliance

- **Zero Hardcoded Secrets:** All credentials pass via environment variables or runtime parameters.
- **Synthetic Test Identities:** All usernames and emails use RFC 2606 reserved domains (`corp.example.com`).
- **Secret Scanning:** Repository verified against `.gitleaks.toml`.

## License

MIT License. See [LICENSE](LICENSE) for details.
