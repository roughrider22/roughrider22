#!/usr/bin/env bash
# ==============================================================================
# Script: asa_ip_discovery.sh
# Purpose: Perimeter Public Subnet & Cisco ASA IP Reconciliation Automation
#
# Description:
#   Automates public IP address discovery, active host sweeps, SSL VPN banner
#   identification (Cisco AnyConnect / WebVPN), and interrogates Cisco ASA
#   firewalls over SSH to map each public IP to its interface, NAT translation,
#   crypto map, ACL, or ARP adjacency.
# ==============================================================================

set -euo pipefail

# --- Configuration & Defaults ---
IP_LIST="${1:-public_ips.txt}"
ASA_HOST="${ASA_HOST:-10.10.10.1}"
ASA_USER="${ASA_USER:-admin}"
OUTPUT_DIR="${OUTPUT_DIR:-./discovery_results}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
REPORT_CSV="${OUTPUT_DIR}/ip_reconciliation_${TIMESTAMP}.csv"

mkdir -p "${OUTPUT_DIR}"

# --- Dependency Verification ---
command -v nmap >/dev/null 2>&1 || { echo "[ERROR] nmap is required. Install via: sudo apt install nmap"; exit 1; }
command -v ssh >/dev/null 2>&1 || { echo "[ERROR] OpenSSH client is required."; exit 1; }

if [[ ! -f "${IP_LIST}" ]]; then
    echo "[!] Target IP file '${IP_LIST}' not found. Creating sample template..."
    cat << 'EOF' > "${IP_LIST}"
# Add one IP address or CIDR per line (e.g., 203.0.113.8/29 or 198.51.100.10)
203.0.113.10
203.0.113.11
203.0.113.12
EOF
    echo "[*] Sample written to ${IP_LIST}. Edit with valid perimeter IPs and re-run."
    exit 0
fi

echo "======================================================================"
echo " Starting Cisco ASA Public IP Reconnaissance & Triangulation Workflow"
echo " Target List : ${IP_LIST}"
echo " ASA Target  : ${ASA_HOST}"
echo " Output Dir  : ${OUTPUT_DIR}"
echo "======================================================================"

# --- Phase 1: Defensive Non-Intrusive Network Sweep ---
echo "[+] Phase 1: Executing TCP SYN ping sweep for responsive hosts..."
# SYN ping on common edge ports (21, 22, 80, 443) to bypass ICMP blocks
sudo nmap -sn -PS21,22,80,443 -iL "${IP_LIST}" -oG "${OUTPUT_DIR}/alive_hosts.gnmap"

grep "Status: Up" "${OUTPUT_DIR}/alive_hosts.gnmap" | awk '{print $2}' > "${OUTPUT_DIR}/alive.txt" || true
ALIVE_COUNT=$(wc -l < "${OUTPUT_DIR}/alive.txt" | tr -d ' ')
echo "    -> Found ${ALIVE_COUNT} responsive host(s)."

if [[ "${ALIVE_COUNT}" -gt 0 ]]; then
    echo "[+] Phase 2: Running light-touch port scan on responsive IPs..."
    # Edge service discovery (SSH, HTTP/S, IPsec IKE/NAT-T, RDP, Alt-HTTP)
    sudo nmap -sS -Pn -T4 -p 21,22,25,80,443,500,4500,3389,8080 \
        -iL "${OUTPUT_DIR}/alive.txt" \
        -oA "${OUTPUT_DIR}/service_scan"

    echo "[+] Phase 3: Inspecting SSL VPN banners & HTTP page titles..."
    # Identify Cisco SSL VPN Service or WebVPN portals
    nmap --script http-title,http-server-header -p 80,443 \
        -iL "${OUTPUT_DIR}/alive.txt" \
        -oN "${OUTPUT_DIR}/web_titles.txt"
fi

# --- Phase 4: Cisco ASA Running-Configuration & State Extraction ---
echo "[+] Phase 4: Querying Cisco ASA (${ASA_HOST}) runtime & configuration tables..."

ASA_OUT="${OUTPUT_DIR}/asa_raw_data.txt"
cat << 'EOF' > "${OUTPUT_DIR}/asa_batch_commands.txt"
terminal pager 0
show version
show run interface | include interface|nameif|ip address
show run all interface | include ip address
show run nat
show run object network
show run object-group network
show run webvpn
show webvpn interface
show asp table socket | include 443
show run crypto map
show crypto ipsec sa
show access-list
show route
show conn
show local-host
show arp
show cdp neighbor detail
exit
EOF

if ssh -o BatchMode=yes -o ConnectTimeout=5 "${ASA_USER}@${ASA_HOST}" "exit" 2>/dev/null; then
    ssh "${ASA_USER}@${ASA_HOST}" < "${OUTPUT_DIR}/asa_batch_commands.txt" > "${ASA_OUT}" 2>&1 || true
    echo "    -> Successfully pulled ASA live telemetry."
else
    echo "    [WARN] Password-less SSH to ${ASA_HOST} failed. Attempting interactive SSH session..."
    ssh "${ASA_USER}@${ASA_HOST}" < "${OUTPUT_DIR}/asa_batch_commands.txt" > "${ASA_OUT}" 2>&1 || {
        echo "    [!] Could not connect to ASA. Writing offline stub for script completion."
        echo "# Offline mock or cached ASA config" > "${ASA_OUT}"
    }
fi

# --- Phase 5: Triangulation & IP Reconciliation Report ---
echo "[+] Phase 5: Correlating scan results against ASA tables..."

# Initialize CSV header
echo "Public_IP,Sweep_Status,Open_Ports,HTTP_Title_Banner,ASA_Interface,NAT_Target,VPN_Binding,Classification" > "${REPORT_CSV}"

while IFS= read -r ip || [[ -n "$ip" ]]; do
    # Skip comments and empty lines
    [[ "$ip" =~ ^#.*$ || -z "$ip" ]] && continue
    ip=$(echo "$ip" | tr -d ' \r\t')

    # 1. Sweep Status
    if grep -qw "$ip" "${OUTPUT_DIR}/alive.txt" 2>/dev/null; then
        STATUS="ACTIVE"
    else
        STATUS="FILTERED_OR_DOWN"
    fi

    # 2. Open Ports
    OPEN_PORTS="none"
    if [[ -f "${OUTPUT_DIR}/service_scan.nmap" ]]; then
        PORTS_FOUND=$(awk -v ip="$ip" '
            $0 ~ "Nmap scan report for " ip {flag=1; next}
            /Nmap scan report for / {flag=0}
            flag && /open/ {print $1}
        ' "${OUTPUT_DIR}/service_scan.nmap" | paste -sd ';' - || true)
        [[ -n "${PORTS_FOUND}" ]] && OPEN_PORTS="${PORTS_FOUND}"
    fi

    # 3. HTTP Title / Banner
    BANNER="N/A"
    if [[ -f "${OUTPUT_DIR}/web_titles.txt" ]]; then
        TITLE=$(awk -v ip="$ip" '
            $0 ~ "Nmap scan report for " ip {flag=1; next}
            /Nmap scan report for / {flag=0}
            flag && /http-title:/ {gsub(/.*http-title: /, ""); print; exit}
        ' "${OUTPUT_DIR}/web_titles.txt" || true)
        [[ -n "${TITLE}" ]] && BANNER="${TITLE//,/ }"
    fi

    # 4. ASA Interface Direct Assignment
    ASA_IF="None"
    if grep -qE "ip address ${ip} " "${ASA_OUT}" 2>/dev/null; then
        ASA_IF=$(grep -B 2 "ip address ${ip} " "${ASA_OUT}" | grep "interface" | awk '{print $2}' | paste -sd ';' -)
    fi

    # 5. ASA NAT Target
    NAT_TARGET="None"
    if grep -q " ${ip}" "${ASA_OUT}" 2>/dev/null; then
        NAT_LINE=$(grep -E "(nat|static).*${ip}" "${ASA_OUT}" | head -n 1 | tr -d '\r' || true)
        [[ -n "${NAT_LINE}" ]] && NAT_TARGET="${NAT_LINE//,/ }"
    fi

    # 6. VPN Binding (SSL AnyConnect or IPsec Crypto Map)
    VPN_BIND="None"
    if grep -q "crypto map.*${ip}" "${ASA_OUT}" 2>/dev/null; then
        VPN_BIND="IPsec-CryptoMap"
    elif grep -q "443.*LISTEN" "${ASA_OUT}" 2>/dev/null && [[ "${ASA_IF}" != "None" ]]; then
        VPN_BIND="WebVPN-AnyConnect"
    fi

    # 7. Triangulation Classification
    if [[ "${ASA_IF}" != "None" ]]; then
        CLASSIFICATION="ASA Interface IP"
    elif [[ "${NAT_TARGET}" != "None" ]]; then
        CLASSIFICATION="Active Static/Dynamic NAT"
    elif [[ "${VPN_BIND}" != "None" ]]; then
        CLASSIFICATION="VPN Endpoint"
    elif [[ "${STATUS}" == "ACTIVE" ]]; then
        CLASSIFICATION="External Active Host (Check Upstream Router / DMZ)"
    else
        CLASSIFICATION="Unassigned / Candidate for Release"
    fi

    echo "${ip},${STATUS},${OPEN_PORTS},${BANNER},${ASA_IF},${NAT_TARGET},${VPN_BIND},${CLASSIFICATION}" >> "${REPORT_CSV}"
    echo "    [*] Analyzed: ${ip} -> ${CLASSIFICATION}"

done < "${IP_LIST}"

echo "======================================================================"
echo " Reconnaissance & IP Reconciliation Complete."
echo " Report Generated: ${REPORT_CSV}"
echo "======================================================================"
