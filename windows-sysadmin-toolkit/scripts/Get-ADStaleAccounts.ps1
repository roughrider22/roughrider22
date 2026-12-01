<#
.SYNOPSIS
    Audits and disables stale Active Directory user or computer accounts.
.DESCRIPTION
    Queries Active Directory for accounts inactive for more than specified days.
    Provides non-destructive audit mode and remediation (disable) mode.
.PARAMETER DaysInactive
    Threshold in days for inactivity. Default is 90 days.
.PARAMETER AccountType
    Type of accounts to query: 'User' or 'Computer'.
.PARAMETER Action
    Operational mode: 'Audit' (default) or 'Disable'.
.NOTES
    Field Engineer Note:
    - Search-ADAccount inspects LastLogonTimestamp, which replicates across DCs
      with up to a 14-day delay. Always run -Action Audit first before disabling.
    - Disabling retains the account SID, mailbox associations, and ACLs, preventing
      irreversible data loss associated with immediate account deletion.
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param (
    [Parameter(Mandatory = $false)]
    [int]$DaysInactive = 90,

    [Parameter(Mandatory = $false)]
    [ValidateSet("User", "Computer")]
    [string]$AccountType = "User",

    [Parameter(Mandatory = $false)]
    [ValidateSet("Audit", "Disable")]
    [string]$Action = "Audit"
)

process {
    $timeSpan = New-TimeSpan -Days $DaysInactive
    $staleAccounts = @()

    try {
        if ($AccountType -eq "User") {
            $staleAccounts = Search-ADAccount -AccountInactive -TimeSpan $timeSpan -UsersOnly -ErrorAction Stop
        }
        else {
            $staleAccounts = Search-ADAccount -AccountInactive -TimeSpan $timeSpan -ComputersOnly -ErrorAction Stop
        }
    }
    catch {
        Write-Error "Failed to query stale accounts: $($_.Exception.Message)"
        return @()
    }

    $report = [System.Collections.Generic.List[PSCustomObject]]::new()

    foreach ($acct in $staleAccounts) {
        $item = [PSCustomObject]@{
            SamAccountName = $acct.SamAccountName
            Name           = $acct.Name
            LastLogonDate  = $acct.LastLogonDate
            Enabled        = $acct.Enabled
            ActionTaken    = "Audited"
        }

        if ($Action -eq "Disable" -and $acct.Enabled) {
            if ($PSCmdlet.ShouldProcess($acct.SamAccountName, "Disable stale account")) {
                try {
                    Disable-ADAccount -Identity $acct.SamAccountName -ErrorAction Stop | Out-Null
                    $item.ActionTaken = "Disabled"
                    $item.Enabled = $false
                }
                catch {
                    $item.ActionTaken = "Failed to disable: $($_.Exception.Message)"
                }
            }
        }

        $report.Add($item)
    }

    return $report
}
