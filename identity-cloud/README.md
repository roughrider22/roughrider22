# VPN migration lab

I use 500 synthetic users to check VPN group assignments before a migration. The Python script validates the CSV, builds Microsoft Graph batches and simulates the responses. It never connects to a tenant.

## Run the simulation

From this directory, run the following command with Python 3.9 or newer.

```bash
python3 scripts/migrate_vpn_users.py --csv-path data/vpn_users_synthetic.csv --report-path reports/migration_audit_report.json --batch-size 20
```

Check that `execution_mode` is `DRY_RUN`. Compare the input count with the valid records and inspect the rejected rows. A simulated success tells you nothing about whether a user can sign in or complete MFA.

## Run the tests

```bash
python3 -m pip install pytest
python3 -m pytest tests
```

The tests cover the synthetic data and reject attempts to run a live migration.

## Review the Terraform example separately

Terraform can change a real tenant. The Python simulation does not require Terraform. The example targets the VPN application and the MFA group. It starts in report-only mode. Supply the object IDs of designated emergency accounts in `emergency_access_user_ids` before enabling enforcement. Review sign-in logs and test emergency access in a lab first.

```bash
cd terraform
terraform init
terraform validate
terraform plan
```

Review the plan for the intended tenant, group scope and exclusions. The plan does not verify that a VPN login works.
