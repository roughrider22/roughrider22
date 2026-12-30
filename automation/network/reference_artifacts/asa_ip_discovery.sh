#!/usr/bin/env bash
# ==============================================================================
# Script: asa_ip_discovery.sh
# Purpose: Perimeter Public Subnet & Cisco ASA IP Reconciliation Automation
#
# Description:
#   Automates public IP address discovery, active host sweeps, SSL VPN banner
#   identification (Cisco Secure Client / WebVPN), and interrogates Cisco ASA
#   firewalls over SSH to map each public IP to its interface, NAT translation,
#   crypto map, ACL, or ARP adjacency.
# ==============================================================================

set -euo pipefail

# --- Configuration & Defaults ---
NMAP_BIN="${NMAP_BIN:-nmap}"
SSH_BIN="${SSH_BIN:-ssh}"
SUDO_BIN="${SUDO_BIN:-}"
SSH_KNOWN_HOSTS="${SSH_KNOWN_HOSTS:-}"

AUTHORIZED="${AUTHORIZED_SCAN:-0}"
POSITIONAL_ARGS=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --confirm-authorized)
            AUTHORIZED=1
            shift
            ;;
        *)
            POSITIONAL_ARGS+=("$1")
            shift
            ;;
    esac
done

IP_LIST="${POSITIONAL_ARGS[0]:-public_ips.txt}"
ASA_HOST="${ASA_HOST:-10.10.10.1}"
ASA_USER="${ASA_USER:-admin}"
OUTPUT_DIR="${OUTPUT_DIR:-./discovery_results}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
REPORT_CSV="${OUTPUT_DIR}/ip_reconciliation_${TIMESTAMP}.csv"

# --- Authorization Safety Guard (Fail-Closed) ---
if [[ "${AUTHORIZED}" != "1" ]]; then
    echo "[ERROR] Safety guard active: unauthorized scan requested." >&2
    echo "        Explicit authorization required before scanning or SSH interrogation." >&2
    echo "        Provide the --confirm-authorized flag or set AUTHORIZED_SCAN=1." >&2
    exit 2
fi

mkdir -p "${OUTPUT_DIR}"

# --- Target IP List Handling ---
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

# --- Dependency Verification ---
command -v "${NMAP_BIN}" >/dev/null 2>&1 || { echo "[ERROR] nmap binary '${NMAP_BIN}' not found or not executable."; exit 1; }
command -v "${SSH_BIN}" >/dev/null 2>&1 || { echo "[ERROR] ssh binary '${SSH_BIN}' not found or not executable."; exit 1; }

# --- Target Input Validation Helper ---
is_valid_ipv4_or_cidr() {
    local target="$1"
    if [[ ! "${target}" =~ ^([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})(/([0-9]{1,2}))?$ ]]; then
        return 1
    fi
    local o1="${BASH_REMATCH[1]}"
    local o2="${BASH_REMATCH[2]}"
    local o3="${BASH_REMATCH[3]}"
    local o4="${BASH_REMATCH[4]}"
    local prefix="${BASH_REMATCH[6]}"

    if (( 10#${o1} > 255 || 10#${o2} > 255 || 10#${o3} > 255 || 10#${o4} > 255 )); then
        return 1
    fi
    if [[ -n "${prefix}" ]]; then
        if (( 10#${prefix} > 32 )); then
            return 1
        fi
    fi
    return 0
}

# --- Target Input Validation ---
VALIDATED_IPS="${OUTPUT_DIR}/validated_targets.txt"
: > "${VALIDATED_IPS}"
while IFS= read -r raw_line || [[ -n "${raw_line}" ]]; do
    trimmed=$(echo "${raw_line}" | tr -d ' \r\t')
    [[ "${trimmed}" =~ ^#.*$ || -z "${trimmed}" ]] && continue
    if is_valid_ipv4_or_cidr "${trimmed}"; then
        echo "${trimmed}" >> "${VALIDATED_IPS}"
    else
        echo "    [WARN] Skipping malformed IP target: ${trimmed}" >&2
    fi
done < "${IP_LIST}"

if [[ ! -s "${VALIDATED_IPS}" ]]; then
    echo "[!] No valid IPv4 or CIDR targets found in '${IP_LIST}'. Exiting." >&2
    exit 0
fi

NMAP_CMD=()
if [[ -n "${SUDO_BIN}" ]]; then
    NMAP_CMD=("${SUDO_BIN}" "${NMAP_BIN}")
else
    NMAP_CMD=("${NMAP_BIN}")
fi

echo "======================================================================"
echo " Starting Cisco ASA Public IP Reconnaissance & Triangulation Workflow"
echo " Target List : ${IP_LIST}"
echo " ASA Target  : ${ASA_HOST}"
echo " Output Dir  : ${OUTPUT_DIR}"
echo "======================================================================"

# --- Phase 1: Defensive Non-Intrusive Network Sweep ---
echo "[+] Phase 1: Executing TCP SYN ping sweep for responsive hosts..."
"${NMAP_CMD[@]}" -sn -PS21,22,80,443 -iL "${VALIDATED_IPS}" -oG "${OUTPUT_DIR}/alive_hosts.gnmap"

grep "Status: Up" "${OUTPUT_DIR}/alive_hosts.gnmap" | awk '{print $2}' > "${OUTPUT_DIR}/alive.txt" || true
ALIVE_COUNT=$(wc -l < "${OUTPUT_DIR}/alive.txt" | tr -d ' ')
echo "    -> Found ${ALIVE_COUNT} responsive host(s)."

if [[ "${ALIVE_COUNT}" -gt 0 ]]; then
    echo "[+] Phase 2: Running light-touch port scan on responsive IPs..."
    SCAN_TYPE="-sS"
    if [[ "${EUID:-$(id -u)}" -ne 0 && -z "${SUDO_BIN}" ]]; then
        SCAN_TYPE="-sT"
    fi
    "${NMAP_CMD[@]}" "${SCAN_TYPE}" -Pn -T4 -p 21,22,25,80,443,500,4500,3389,8080 \
        -iL "${OUTPUT_DIR}/alive.txt" \
        -oA "${OUTPUT_DIR}/service_scan"

    echo "[+] Phase 3: Inspecting SSL VPN banners & HTTP page titles..."
    "${NMAP_BIN}" --script http-title,http-server-header -p 80,443 \
        -iL "${OUTPUT_DIR}/alive.txt" \
        -oN "${OUTPUT_DIR}/web_titles.txt"
fi

# --- Phase 4: Cisco ASA Running-Configuration & State Extraction ---
echo "[+] Phase 4: Querying Cisco ASA (${ASA_HOST}) runtime & configuration tables..."

ASA_OUT="${OUTPUT_DIR}/asa_raw_data.txt"
ASA_CMDS="$(mktemp "${TMPDIR:-/tmp}/asa_batch_commands.XXXXXX")"
chmod 600 "${ASA_CMDS}"
trap 'rm -f "${ASA_CMDS}"' EXIT

cat << 'EOF' > "${ASA_CMDS}"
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

SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=yes)
if [[ -n "${SSH_KNOWN_HOSTS}" ]]; then
    SSH_OPTS+=(-o "UserKnownHostsFile=${SSH_KNOWN_HOSTS}")
fi

ASA_TELEMETRY_OK=1
if "${SSH_BIN}" "${SSH_OPTS[@]}" "${ASA_USER}@${ASA_HOST}" "exit" 2>/dev/null; then
    if "${SSH_BIN}" "${SSH_OPTS[@]}" "${ASA_USER}@${ASA_HOST}" < "${ASA_CMDS}" > "${ASA_OUT}" 2>&1; then
        if [[ ! -s "${ASA_OUT}" ]] || ! grep -qE "(interface |ip address|Cisco Adaptive Security Appliance|nat|crypto map|443)" "${ASA_OUT}" 2>/dev/null; then
            ASA_TELEMETRY_OK=0
        fi
    else
        ASA_TELEMETRY_OK=0
    fi
else
    echo "    [WARN] Non-interactive SSH to ${ASA_HOST} failed or host key unverified." >&2
    ASA_TELEMETRY_OK=0
fi

if [[ "${ASA_TELEMETRY_OK}" -eq 1 ]]; then
    echo "    -> Successfully pulled ASA live telemetry."
else
    echo "[ERROR] ASA SSH/telemetry pull failed or returned empty/malformed output; failing closed." >&2
fi

# --- Phase 5: Triangulation & IP Reconciliation Report ---
echo "[+] Phase 5: Correlating scan results against ASA tables..."

# CSV Sanitization Helper: strip CR/LF, neutralize formula injection, escape quotes, quote field
csv_sanitize() {
    local val="$1"
    val="${val//$'\r'/}"
    val="${val//$'\n'/}"
    if [[ "$val" =~ ^[=+@-] ]]; then
        val="'${val}"
    fi
    val="${val//\"/\"\"}"
    printf '"%s"' "$val"
}

# Initialize CSV header
echo "Public_IP,Sweep_Status,Open_Ports,HTTP_Title_Banner,ASA_Interface,NAT_Target,VPN_Binding,Classification" > "${REPORT_CSV}"

while IFS= read -r ip || [[ -n "$ip" ]]; do
    ip=$(echo "$ip" | tr -d ' \r\t')
    [[ "$ip" =~ ^#.*$ || -z "$ip" ]] && continue

    if ! is_valid_ipv4_or_cidr "${ip}"; then
        echo "    [WARN] Skipping invalid IP format: ${ip}" >&2
        continue
    fi

    ESCAPED_IP="${ip//./\\.}"

    # 1. Sweep Status (fixed-string matching)
    if grep -Fqw "$ip" "${OUTPUT_DIR}/alive.txt" 2>/dev/null; then
        STATUS="ACTIVE"
    else
        STATUS="FILTERED_OR_DOWN"
    fi

    # 2. Open Ports (exact target matching in awk)
    OPEN_PORTS="none"
    if [[ -f "${OUTPUT_DIR}/service_scan.nmap" ]]; then
        PORTS_FOUND=$(awk -v ip="$ip" '
            $1 == "Nmap" && $2 == "scan" && $3 == "report" && $4 == "for" {
                target = $NF
                gsub(/[()]/, "", target)
                if (target == ip) { flag = 1; next } else { flag = 0 }
            }
            flag && /^[0-9]+\/[a-z]+/ && /open/ { print $1 }
        ' "${OUTPUT_DIR}/service_scan.nmap" | paste -sd ';' - || true)
        [[ -n "${PORTS_FOUND}" ]] && OPEN_PORTS="${PORTS_FOUND}"
    fi

    # 3. HTTP Title / Banner (exact target matching in awk)
    BANNER="N/A"
    if [[ -f "${OUTPUT_DIR}/web_titles.txt" ]]; then
        TITLE=$(awk -v ip="$ip" '
            $1 == "Nmap" && $2 == "scan" && $3 == "report" && $4 == "for" {
                target = $NF
                gsub(/[()]/, "", target)
                if (target == ip) { flag = 1; next } else { flag = 0 }
            }
            flag && /http-title:/ { gsub(/.*http-title: /, ""); print; exit }
        ' "${OUTPUT_DIR}/web_titles.txt" || true)
        [[ -n "${TITLE}" ]] && BANNER="${TITLE//,/ }"
    fi

    # 4. ASA Interface Direct Assignment
    ASA_IF="None"
    if [[ "${ASA_TELEMETRY_OK}" -eq 1 && -f "${ASA_OUT}" ]]; then
        IF_FOUND=$(awk -v ip="${ESCAPED_IP}" '
            /^interface/ { iface = $2 }
            $0 ~ ("ip address +" ip "( +|$)") { print iface }
        ' "${ASA_OUT}" 2>/dev/null | paste -sd ';' - || true)
        [[ -n "${IF_FOUND}" ]] && ASA_IF="${IF_FOUND}"
    fi

    # 5. ASA NAT Target
    NAT_TARGET="None"
    if [[ "${ASA_TELEMETRY_OK}" -eq 1 && -f "${ASA_OUT}" ]]; then
        NAT_LINE=$(grep -E "(nat|static).*(^|[^0-9.])${ESCAPED_IP}([^0-9.]|$)" "${ASA_OUT}" 2>/dev/null | head -n 1 | tr -d '\r' || true)
        if [[ -n "${NAT_LINE}" ]]; then
            NAT_TARGET="${NAT_LINE//,/ }"
        fi
    fi

    # 6. VPN Binding (SSL Cisco Secure Client or IPsec Crypto Map)
    VPN_BIND="None"
    if [[ "${ASA_TELEMETRY_OK}" -eq 1 && -f "${ASA_OUT}" ]]; then
        if grep -qE "crypto map.*(^|[^0-9.])${ESCAPED_IP}([^0-9.]|$)" "${ASA_OUT}" 2>/dev/null; then
            VPN_BIND="IPsec-CryptoMap"
        elif grep -q "443.*LISTEN" "${ASA_OUT}" 2>/dev/null && [[ "${ASA_IF}" != "None" ]]; then
            VPN_BIND="WebVPN-CiscoSecureClient"
        fi
    fi

    # 7. Triangulation Classification
    if [[ "${ASA_TELEMETRY_OK}" -eq 0 ]]; then
        CLASSIFICATION="UNKNOWN / ERROR (ASA unreachable)"
    elif [[ "${ASA_IF}" != "None" ]]; then
        CLASSIFICATION="ASA Interface IP"
    elif [[ "${NAT_TARGET}" != "None" ]]; then
        CLASSIFICATION="Active Static/Dynamic NAT"
    elif [[ "${VPN_BIND}" != "None" ]]; then
        CLASSIFICATION="VPN Endpoint"
    elif [[ "${STATUS}" == "ACTIVE" ]]; then
        CLASSIFICATION="External Active Host"
    else
        CLASSIFICATION="Unassigned / Candidate for Release"
    fi

    ROW="$(csv_sanitize "$ip"),$(csv_sanitize "$STATUS"),$(csv_sanitize "$OPEN_PORTS"),$(csv_sanitize "$BANNER"),$(csv_sanitize "$ASA_IF"),$(csv_sanitize "$NAT_TARGET"),$(csv_sanitize "$VPN_BIND"),$(csv_sanitize "$CLASSIFICATION")"
    echo "${ROW}" >> "${REPORT_CSV}"
    echo "    [*] Analyzed: ${ip} -> ${CLASSIFICATION}"

done < "${VALIDATED_IPS}"

echo "======================================================================"
echo " Reconnaissance & IP Reconciliation Complete."
echo " Report Generated: ${REPORT_CSV}"
echo "======================================================================"

if [[ "${ASA_TELEMETRY_OK}" -eq 0 ]]; then
    exit 3
fi
