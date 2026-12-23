Describe "New-ADUserBatch" {
    BeforeAll {
        function global:Get-ADUser {}
        function global:New-ADUser {}
        function global:Add-ADGroupMember {}
        $script:ScriptPath = Join-Path $PSScriptRoot ".." "scripts" "New-ADUserBatch.ps1"
        $script:TestPassword = ConvertTo-SecureString "MockTestInput-NotARealSecret" -AsPlainText -Force
    }

    Context "Validation and Missing Fields" {
        It "Fails when mandatory attributes are missing" {
            $testUsers = @(
                [PSCustomObject]@{ SamAccountName = "jdoe"; GivenName = ""; Surname = "Doe" }
            )
            
            $results = & $script:ScriptPath -Users $testUsers -DefaultPassword $script:TestPassword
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

            $results = & $script:ScriptPath -Users $testUsers -DefaultPassword $script:TestPassword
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
                [PSCustomObject]@{ SamAccountName = "asmith"; GivenName = "Alice"; Surname = "Smith"; Department = "Finance" }
            )

            $results = & $script:ScriptPath -Users $testUsers -GroupName "Finance-Users" -DefaultPassword $script:TestPassword
            $results.Count | Should -Be 1
            $results[0].Status | Should -Be "Created"
            $results[0].Reason | Should -Be "Success"

            Should -Invoke -CommandName New-ADUser -Times 1 -Exactly
            Should -Invoke -CommandName Add-ADGroupMember -Times 1 -Exactly
        }
    }

    Context "Secure Password Input" {
        BeforeEach {
            Mock Get-ADUser {}
            Mock New-ADUser {}
            Mock Add-ADGroupMember {}
            Mock Read-Host {}
            $script:ValidUsers = @(
                [PSCustomObject]@{ SamAccountName = "bwilson"; GivenName = "Bob"; Surname = "Wilson"; Department = "IT" }
            )
        }

        It "Prompts securely and creates no account when no password is supplied and the prompt is refused" {
            { & $script:ScriptPath -Users $script:ValidUsers } | Should -Throw "*secure password is required*"
            Should -Invoke -CommandName Read-Host -Times 1 -Exactly -ParameterFilter { $AsSecureString -eq $true }
            Should -Invoke -CommandName New-ADUser -Times 0 -Exactly
            Should -Invoke -CommandName Get-ADUser -Times 0 -Exactly
        }

        It "Creates no account when the secure prompt fails" {
            Mock Read-Host { throw "prompt unavailable" }
            { & $script:ScriptPath -Users $script:ValidUsers } | Should -Throw "*secure password is required*"
            Should -Invoke -CommandName New-ADUser -Times 0 -Exactly
        }

        It "Creates no account when an empty secure string is supplied and the prompt is refused" {
            $empty = [System.Security.SecureString]::new()
            { & $script:ScriptPath -Users $script:ValidUsers -DefaultPassword $empty } | Should -Throw "*secure password is required*"
            Should -Invoke -CommandName New-ADUser -Times 0 -Exactly
        }

        It "Uses the password entered at the secure prompt" {
            Mock Read-Host { ConvertTo-SecureString "MockPromptInput-NotARealSecret" -AsPlainText -Force }
            $results = & $script:ScriptPath -Users $script:ValidUsers
            $results[0].Status | Should -Be "Created"
            Should -Invoke -CommandName Read-Host -Times 1 -Exactly
            Should -Invoke -CommandName New-ADUser -Times 1 -Exactly
        }

        It "Does not prompt when a secure password is supplied" {
            $pw = ConvertTo-SecureString "MockSuppliedInput-NotARealSecret" -AsPlainText -Force
            $results = & $script:ScriptPath -Users $script:ValidUsers -DefaultPassword $pw
            $results[0].Status | Should -Be "Created"
            Should -Invoke -CommandName Read-Host -Times 0 -Exactly
            Should -Invoke -CommandName New-ADUser -Times 1 -Exactly
        }
    }
}
