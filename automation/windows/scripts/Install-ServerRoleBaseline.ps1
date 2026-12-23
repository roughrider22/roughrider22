<#
.SYNOPSIS
    Installs baseline Windows Server roles and administration tools.
.DESCRIPTION
    Validates presence of required administration tools (RSAT, BitLocker) and installs missing features.
.PARAMETER Features
    Array of Windows feature names to ensure installed.
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param (
    [Parameter(Mandatory = $false)]
    [string[]]$Features = @("RSAT-AD-PowerShell", "BitLocker", "Telnet-Client")
)

process {
    $results = [System.Collections.Generic.List[PSCustomObject]]::new()

    foreach ($feature in $Features) {
        $state = $null
        try {
            $state = Get-WindowsFeature -Name $feature -ErrorAction Stop
        }
        catch {
            $results.Add([PSCustomObject]@{
                Feature = $feature
                Status  = "Failed"
                Detail  = "Lookup failed: $($_.Exception.Message)"
            })
            continue
        }

        if ($state.Installed) {
            $results.Add([PSCustomObject]@{
                Feature = $feature
                Status  = "AlreadyInstalled"
                Detail  = "Feature is already present"
            })
        }
        else {
            if ($PSCmdlet.ShouldProcess($feature, "Install Windows Feature")) {
                try {
                    $installResult = Install-WindowsFeature -Name $feature -IncludeManagementTools -ErrorAction Stop
                    $results.Add([PSCustomObject]@{
                        Feature        = $feature
                        Status         = "Installed"
                        RestartNeeded  = $installResult.RestartNeeded
                        Success        = $installResult.Success
                        Detail         = "Installation successful"
                    })
                }
                catch {
                    $results.Add([PSCustomObject]@{
                        Feature = $feature
                        Status  = "Failed"
                        Detail  = $_.Exception.Message
                    })
                }
            }
        }
    }

    return $results
}
