# Standard Operating Procedure: Homelab and Automation Testbed Setup

---

## Index
1. Executive Summary (BLUF)
2. Operating Parameters & Prerequisites
3. Phase 1: Core System Utilities Deployment
4. Phase 2: Docker Engine & Container Runtime Setup
5. Phase 3: Isolated Python Virtual Environment Configuration
6. Phase 4: Ansible Automation Engine Installation
7. Phase 5: PowerShell 7 & Pester Testing Framework Setup
8. Phase 6: HashiCorp Terraform CLI Deployment
9. Phase 7: Integrated Environment Verification
10. Project Validation Runs
11. Contingency & Troubleshooting Matrix
12. Authoritative References & Doctrine

---

## 1. Executive Summary (BLUF)
Bottom Line Up Front: This Standard Operating Procedure (SOP) directs the end-to-end configuration of a local systems engineering testbed on Ubuntu Linux (22.04/24.04 LTS or WSL2). Following this procedure installs six foundational toolsets (Docker, Python 3 venv, Ansible Core, PowerShell 7, Pester, and Terraform) and validates their runtime health. Execution time is approximately 15 minutes. Successful completion is verified when all checks in the integrated diagnostic script return `PASS`.

---

## 2. Operating Parameters & Prerequisites
- **Target OS:** Ubuntu 22.04 LTS, Ubuntu 24.04 LTS, or Windows Subsystem for Linux (WSL2 with Ubuntu).
- **Privilege Level:** Local user account with `sudo` administrative rights.
- **Network Requirements:** Outbound access via TCP port 80 and 443 for software repositories.
- **Terminal Execution Rules:**
  - Copy and paste commands directly into the terminal shell.
  - Do not type the leading `$` prompt character.
  - When prompted for a `sudo` password, keystrokes are hidden. Type the password and press Enter.

---

## 3. Phase 1: Core System Utilities Deployment
Install baseline packages required to fetch keys, extract archives, and build native extensions.

### Step 1.1: Update Repository Cache and Install Tooling
```bash
sudo apt-get update && sudo apt-get install -y \
    ca-certificates \
    curl \
    gnupg \
    lsb-release \
    git \
    build-essential \
    python3 \
    python3-pip \
    python3-venv \
    jq \
    tree \
    unzip
```

### Verification
```bash
git --version && curl --version | head -n 1
```
**Expected Output:** Git version (`git version 2.x`) and curl version (`curl 7.x` or `8.x`).

*Field Note: If apt fails with a lock error (`Could not get lock /var/lib/dpkg/lock-frontend`), an automatic system update is in progress. Wait 60 seconds for background maintenance to release the lock, or verify with `ps aux | grep apt`.*

---

## 4. Phase 2: Docker Engine & Container Runtime Setup
Deploy Docker Community Edition to host telemetry collectors, database backends, and virtual network nodes.

### Step 2.1: Register Docker Official GPG Key
```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

### Step 2.2: Add Upstream Docker APT Repository
```bash
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
```

### Step 2.3: Install Docker Engine Packages
```bash
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

### Step 2.4: Grant User Access & Enable Daemon
```bash
sudo usermod -aG docker $USER
sudo systemctl enable --now docker
```
To refresh group membership immediately without logging out of the session:
```bash
newgrp docker
```

### Verification
```bash
docker run --rm hello-world
```
**Expected Output:** `Hello from Docker! This message shows that your installation appears to be working correctly.`

*Field Note: Under WSL2, if systemd is disabled, run `sudo service docker start` manually or ensure `/etc/wsl.conf` includes `[boot]\nsystemd=true`.*

---

## 5. Phase 3: Isolated Python Virtual Environment Configuration
Configure a dedicated Python virtual environment to isolate library dependencies and prevent package collision with OS-managed Python binaries.

### Step 3.1: Instantiate Virtual Environment Directory
```bash
mkdir -p ~/venvs
python3 -m venv ~/venvs/portfolio
```

### Step 3.2: Activate Environment & Install Dependencies
```bash
source ~/venvs/portfolio/bin/activate
pip install --upgrade pip setuptools wheel
pip install \
    ansible-core \
    netmiko \
    pytest \
    pytest-cov \
    pydantic \
    pyyaml \
    pandas \
    requests
```

### Verification
```bash
pytest --version
```
**Expected Output:** `pytest 8.x.x` (or later) executed from `~/venvs/portfolio/bin/pytest`.

*Field Note: Always check that your shell prompt shows `(portfolio)` before installing packages or executing test suites. If it does not, run `source ~/venvs/portfolio/bin/activate`.*

---

## 6. Phase 4: Ansible Automation Engine Installation
Configure Ansible modules and collections for network and systems configuration.

### Step 4.1: Install Core Network Collections
Ensure the virtual environment is active:
```bash
source ~/venvs/portfolio/bin/activate
ansible-galaxy collection install cisco.ios community.general
```

### Verification
```bash
ansible --version
```
**Expected Output:** Core version details matching `ansible [core 2.x.x]`.

*Field Note: In lab environments without external switch access, Ansible playbooks can run in check mode (`--check`) against mock inventory without throwing transport errors.*

---

## 7. Phase 5: PowerShell 7 & Pester Testing Framework Setup
Install PowerShell 7 (pwsh) for cross-platform Windows Systems Administration, Active Directory scripting, and Pester automated unit testing.

### Step 5.1: Register Microsoft Debian/Ubuntu Repository
```bash
curl -fsSL https://packages.microsoft.com/config/ubuntu/$(lsb_release -rs)/packages-microsoft-prod.deb -o packages-microsoft-prod.deb
sudo dpkg -i packages-microsoft-prod.deb
rm packages-microsoft-prod.deb
sudo apt-get update
sudo apt-get install -y powershell
```

### Step 5.2: Install Pester Module
```bash
pwsh -NoProfile -Command '
    Set-PSRepository -Name PSGallery -InstallationPolicy Trusted
    Install-Module -Name Pester -Force -SkipPublisherCheck -Scope CurrentUser
'
```

### Verification
```bash
pwsh -NoProfile -Command 'Get-Module -ListAvailable Pester | Select-Object Name, Version'
```
**Expected Output:** Pester module entry with version `5.x.x` or `6.x.x`.

*Field Note: When writing Pester tests on Linux that interact with Active Directory cmdlets, mock the target cmdlets in the `BeforeAll` block using `function global:<CmdletName> {}` to allow tests to validate offline.*

---

## 8. Phase 6: HashiCorp Terraform CLI Deployment
Install Terraform CLI for infrastructure-as-code orchestration.

### Step 8.1: Configure HashiCorp Repository Key & Source
```bash
wget -O- https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | \
    sudo tee /etc/apt/sources.list.d/hashicorp.list
sudo apt-get update && sudo apt-get install -y terraform
```

### Verification
```bash
terraform version
```
**Expected Output:** `Terraform v1.x.x`.

*Field Note: Run `terraform fmt -check` on code files before submitting to catch syntax or formatting deviations before test passes.*

---

## 9. Phase 7: Integrated Environment Verification
Execute a consolidated diagnostic script to confirm all components are operational in a single run.

### Step 9.1: Deploy Diagnostic Script
```bash
cat << 'EOF' > ~/verify-environment.sh
#!/usr/bin/env bash

GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

test_tool() {
    local cmd=$1
    local name=$2
    if command -v "$cmd" &> /dev/null; then
        echo -e "[${GREEN}PASS${NC}] $name: $($cmd --version 2>&1 | head -n 1)"
    else
        echo -e "[${RED}FAIL${NC}] $name ($cmd) is missing."
    fi
}

echo "============================================"
echo " Homelab Testbed Diagnostic Check           "
echo "============================================"

test_tool git "Git"
test_tool docker "Docker Engine"
test_tool python3 "Python 3"
test_tool pwsh "PowerShell 7"
test_tool terraform "Terraform"

if [ -d "$HOME/venvs/portfolio" ]; then
    echo -e "[${GREEN}PASS${NC}] Python Virtual Environment: ~/venvs/portfolio active"
    source "$HOME/venvs/portfolio/bin/activate"
    test_tool pytest "Pytest"
    test_tool ansible "Ansible Core"
else
    echo -e "[${RED}FAIL${NC}] Python Virtual Environment: ~/venvs/portfolio missing"
fi

pwsh -NoProfile -Command '
    $p = Get-Module -ListAvailable Pester | Select-Object -First 1
    if ($p) {
        Write-Host "[\033[0;32mPASS\033[0m] Pester Module: Version $($p.Version)"
    } else {
        Write-Host "[\033[0;31mFAIL\033[0m] Pester Module: Missing"
    }
'

echo "============================================"
echo " Diagnostic Check Complete                  "
echo "============================================"
EOF

chmod +x ~/verify-environment.sh
```

### Step 9.2: Execute Check
```bash
~/verify-environment.sh
```
**Expected Output:** `[PASS]` indicator for all tested utilities.

---

## 10. Project Validation Runs
Clone the repository, then run the automated test suite of each project:

```bash
git clone https://github.com/roughrider22/roughrider22.git ~/portfolio
```

### 10.1 Network Automation Lab
```bash
cd ~/portfolio/network-automation
source ~/venvs/portfolio/bin/activate
pytest tests/ -v
```
*Pass Criteria: 19 passed.*

### 10.2 Windows Sysadmin Toolkit
```bash
cd ~/portfolio/windows-sysadmin-toolkit
pwsh -NoProfile -Command "Invoke-Pester -Path tests/ -Output Detailed"
```
*Pass Criteria: 8 passed.*

### 10.3 Identity & Cloud Engineering
```bash
cd ~/portfolio/identity-cloud
source ~/venvs/portfolio/bin/activate
pytest tests/ -v
```
*Pass Criteria: 24 passed.*

### 10.4 ITSM Operational Playbooks
```bash
cd ~/portfolio/itsm-playbooks
python3 scripts/validate_playbooks.py
```
*Pass Criteria: 10 playbooks verified, 0 broken links.*

### 10.5 AI Agent Operations
```bash
cd ~/portfolio/ai-agent-operations
source ~/venvs/portfolio/bin/activate
pytest tests/ -v
```
*Pass Criteria: 55 passed.*

---

## 11. Contingency & Troubleshooting Matrix

| Symptom / Error | Root Cause | Corrective Action |
| :--- | :--- | :--- |
| `permission denied while trying to connect to the Docker daemon` | User account group change not active in current session. | Run `newgrp docker` or log out and log back in. |
| `Command 'pytest' not found` | Virtual environment is inactive. | Execute `source ~/venvs/portfolio/bin/activate`. |
| `dpkg: error: dpkg frontend lock` | Background process (`unattended-upgrades` or `apt`) holds database lock. | Wait 60 seconds, or inspect with `ps aux \| grep apt` before retrying. |
| `Import-Module: The specified module 'Pester' was not found` | Pester was installed in a different user scope. | Execute `pwsh -NoProfile -Command "Install-Module Pester -Force -Scope CurrentUser"`. |
| `cisco.ios collection not found` | Ansible galaxy collection missing from environment path. | Run `ansible-galaxy collection install cisco.ios --force`. |

---

## 12. Authoritative References & Doctrine
1. **ITIL 4 Framework:** [Axelos ITIL 4 Documentation](https://www.axelos.com/)
2. **NIST SP 800-53 Rev. 5 & SP 800-61 Rev. 2:** [NIST Computer Security Resource Center](https://csrc.nist.gov/)
3. **PCI DSS v4.0:** [PCI Security Standards Council](https://www.pcisecuritystandards.org/)
4. **ISO/IEC 27001:2022:** [International Organization for Standardization](https://www.iso.org/)
5. **Docker Official Setup:** [Docker Engine on Ubuntu Documentation](https://docs.docker.com/engine/install/ubuntu/)
6. **Python Virtual Environments (PEP 405):** [Python Documentation](https://docs.python.org/3/tutorial/venv.html)
7. **Ansible Automation:** [Ansible Documentation](https://docs.ansible.com/ansible/latest/getting_started/index.html)
8. **PowerShell on Linux:** [Microsoft Learn](https://learn.microsoft.com/en-us/powershell/scripting/install/install-ubuntu)
9. **Pester Framework:** [Pester Documentation](https://pester.dev/docs/quick-start)
10. **HashiCorp Terraform:** [Terraform CLI Documentation](https://developer.hashicorp.com/terraform/install)
11. **Technical Writing Standard:** [ASD-STE100 Official Standard](https://asd-ste100.org/)
