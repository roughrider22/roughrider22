<#
.SYNOPSIS
    Provisions Active Directory users from input objects or CSV data.
.DESCRIPTION
    Validates input fields, checks for duplicate accounts, requires a secure initial password
    (passed as a parameter or entered at a secure prompt), creates accounts, and assigns
    baseline security groups.
.PARAMETER Users
    An array of PSCustomObjects containing SamAccountName, GivenName, Surname, Department, Path.
.PARAMETER DefaultPassword
    A secure string for initial account creation. If omitted or empty, the script prompts
    for the password with a secure prompt and stops if no password is entered.
.PARAMETER GroupName
    An optional AD security group to add new users to.
.PARAMETER Domain
    An optional AD domain suffix for the UserPrincipalName. Default contoso.local.
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param (
    [Parameter(Mandatory = $true, ValueFromPipeline = $true)]
    [array]$Users,

    [Parameter(Mandatory = $false)]
    [System.Security.SecureString]$DefaultPassword,

    [Parameter(Mandatory = $false)]
    [string]$GroupName = "Domain Users",

    [Parameter(Mandatory = $false)]
    [string]$Domain = "contoso.local"
)

begin {
    $results = [System.Collections.Generic.List[PSCustomObject]]::new()
    
    if (-not $DefaultPassword -or $DefaultPassword.Length -eq 0) {
        try {
            $DefaultPassword = Read-Host -Prompt 'Enter the initial password for new accounts' -AsSecureString -ErrorAction Stop
        }
        catch {
            throw 'A secure password is required before any account is created. No account was created.'
        }
        if (-not $DefaultPassword -or $DefaultPassword.Length -eq 0) {
            throw 'A secure password is required before any account is created. No account was created.'
        }
    }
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
                $userParams = @{
                    SamAccountName        = $user.SamAccountName
                    UserPrincipalName     = "$($user.SamAccountName)@$Domain"
                    Name                  = "$($user.GivenName) $($user.Surname)"
                    GivenName             = $user.GivenName
                    Surname               = $user.Surname
                    Department            = $user.Department
                    AccountPassword       = $DefaultPassword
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
