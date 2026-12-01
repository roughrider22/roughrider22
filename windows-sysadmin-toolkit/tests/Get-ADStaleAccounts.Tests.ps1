Describe "Get-ADStaleAccounts" {
    BeforeAll {
        function global:Search-ADAccount {}
        function global:Disable-ADAccount {}
        $script:ScriptPath = Join-Path $PSScriptRoot ".." "scripts" "Get-ADStaleAccounts.ps1"
    }

    Context "Audit Mode" {
        It "Returns list of inactive user accounts without disabling them" {
            Mock Search-ADAccount {
                return @(
                    [PSCustomObject]@{ SamAccountName = "olduser1"; Name = "Old User 1"; LastLogonDate = (Get-Date).AddDays(-120); Enabled = $true },
                    [PSCustomObject]@{ SamAccountName = "olduser2"; Name = "Old User 2"; LastLogonDate = (Get-Date).AddDays(-100); Enabled = $true }
                )
            }
            Mock Disable-ADAccount {}

            $results = & $script:ScriptPath -DaysInactive 90 -AccountType "User" -Action "Audit"
            $results.Count | Should -Be 2
            $results[0].ActionTaken | Should -Be "Audited"
            $results[1].ActionTaken | Should -Be "Audited"
            Should -Invoke -CommandName Disable-ADAccount -Times 0 -Exactly
        }
    }

    Context "Remediation (Disable) Mode" {
        It "Disables active stale user accounts when Action is Disable" {
            Mock Search-ADAccount {
                return @(
                    [PSCustomObject]@{ SamAccountName = "olduser1"; Name = "Old User 1"; LastLogonDate = (Get-Date).AddDays(-120); Enabled = $true }
                )
            }
            Mock Disable-ADAccount {}

            $results = & $script:ScriptPath -DaysInactive 90 -AccountType "User" -Action "Disable"
            $results.Count | Should -Be 1
            $results[0].ActionTaken | Should -Be "Disabled"
            $results[0].Enabled | Should -Be $false
            Should -Invoke -CommandName Disable-ADAccount -Times 1 -Exactly
        }
    }
}
