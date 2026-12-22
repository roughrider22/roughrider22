Describe "New-ADUserBatch" {
    BeforeAll {
        function global:Get-ADUser {}
        function global:New-ADUser {}
        function global:Add-ADGroupMember {}
        $script:ScriptPath = Join-Path $PSScriptRoot ".." "scripts" "New-ADUserBatch.ps1"
    }

    Context "Validation and Missing Fields" {
        It "Fails when mandatory attributes are missing" {
            $testUsers = @(
                [PSCustomObject]@{ SamAccountName = "jdoe"; GivenName = ""; Surname = "Doe" }
            )
            
            $results = & $script:ScriptPath -Users $testUsers
            $results.Count | Should -Be 1
            $results[0].Status | Should -Be "Failed"
            $results[0].Reason | Should -Be "Missing mandatory attributes"
        }
    }

    Context "Duplicate Detection" {
        It "Skips creation when user already exists in Active Directory" {
            Mock Get-ADUser {
                return [PSCustomObject]@{ SamAccountName = "jdoe"; Enabled = $true }
            }

            $testUsers = @(
                [PSCustomObject]@{ SamAccountName = "jdoe"; GivenName = "John"; Surname = "Doe"; Department = "IT" }
            )

            $results = & $script:ScriptPath -Users $testUsers
            $results.Count | Should -Be 1
            $results[0].Status | Should -Be "Skipped"
            $results[0].Reason | Should -Be "Account already exists"
            Should -Invoke -CommandName Get-ADUser -Times 1 -Exactly
        }
    }

    Context "Successful Account Provisioning" {
        It "Creates new AD user and adds to specified security group" {
            Mock Get-ADUser {}
            Mock New-ADUser {}
            Mock Add-ADGroupMember {}

            $testUsers = @(
                [PSCustomObject]@{ SamAccountName = "asmith"; GivenName = "Alice"; Surname = "Smith"; Department = "Finance"; InitialPassword = (ConvertTo-SecureString ([guid]::NewGuid().ToString()) -AsPlainText -Force) }
            )

            $results = & $script:ScriptPath -Users $testUsers -GroupName "Finance-Users"
            $results.Count | Should -Be 1
            $results[0].Status | Should -Be "Created"
            $results[0].Reason | Should -Be "Success"

            Should -Invoke -CommandName New-ADUser -Times 1 -Exactly
            Should -Invoke -CommandName Add-ADGroupMember -Times 1 -Exactly
        }
    }

    It "Rejects missing initial credentials before provisioning" {
        Mock Get-ADUser {}
        Mock New-ADUser {}
        $user = [PSCustomObject]@{ SamAccountName = "test"; GivenName = "Example"; Surname = "User" }
        $result = & $script:ScriptPath -Users @($user)
        $result.Status | Should -Be "Failed"
        Should -Invoke -CommandName New-ADUser -Times 0 -Exactly
    }
}
