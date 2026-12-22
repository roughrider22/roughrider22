<#
.SYNOPSIS
    Provisions Active Directory users from input objects or CSV data.
.DESCRIPTION
    Validates input fields, checks for duplicate accounts, requires a secure initial password for each new user,
    creates accounts, and assigns baseline security groups.
.PARAMETER Users
    An array of PSCustomObjects containing SamAccountName, GivenName, Surname, Department, Path, and InitialPassword (SecureString).
.PARAMETER GroupName
    An optional AD security group to add new users to.
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param (
    [Parameter(Mandatory = $true, ValueFromPipeline = $true)]
    [array]$Users,

    [Parameter(Mandatory = $false)]
    [string]$GroupName = "Domain Users"
)

begin {
    $results = [System.Collections.Generic.List[PSCustomObject]]::new()
}

process {
    foreach ($user in $Users) {
        if (-not $user.SamAccountName -or -not $user.GivenName -or -not $user.Surname) {
            $results.Add([PSCustomObject]@{
                SamAccountName = $user.SamAccountName
                Status         = "Failed"
                Reason         = "Missing mandatory attributes"
            })
            continue
        }

        # Check existing user
        $existing = $null
        try {
            $existing = Get-ADUser -Identity $user.SamAccountName -ErrorAction SilentlyContinue
        }
        catch {
            # Catch lookup error if module/command throws non-terminating
            $existing = $null
        }

        if ($existing) {
            $results.Add([PSCustomObject]@{
                SamAccountName = $user.SamAccountName
                Status         = "Skipped"
                Reason         = "Account already exists"
            })
            continue
        }

        if ($PSCmdlet.ShouldProcess($user.SamAccountName, "Create AD User")) {
            try {
                if ($user.InitialPassword -isnot [System.Security.SecureString] -or $user.InitialPassword.Length -eq 0) {
                    throw "Supply a nonempty SecureString in InitialPassword for each new account."
                }
                $userParams = @{
                    SamAccountName        = $user.SamAccountName
                    UserPrincipalName     = "$($user.SamAccountName)@contoso.local"
                    Name                  = "$($user.GivenName) $($user.Surname)"
                    GivenName             = $user.GivenName
                    Surname               = $user.Surname
                    Department            = $user.Department
                    AccountPassword       = $user.InitialPassword
                    Enabled               = $true
                    ChangePasswordAtLogon = $true
                }

                if ($user.Path) {
                    $userParams["Path"] = $user.Path
                }

                New-ADUser @userParams -ErrorAction Stop | Out-Null

                if ($GroupName) {
                    Add-ADGroupMember -Identity $GroupName -Members $user.SamAccountName -ErrorAction Stop | Out-Null
                }

                $results.Add([PSCustomObject]@{
                    SamAccountName = $user.SamAccountName
                    Status         = "Created"
                    Reason         = "Success"
                })
            }
            catch {
                $results.Add([PSCustomObject]@{
                    SamAccountName = $user.SamAccountName
                    Status         = "Failed"
                    Reason         = $_.Exception.Message
                })
            }
        }
    }
}

end {
    return $results
}
