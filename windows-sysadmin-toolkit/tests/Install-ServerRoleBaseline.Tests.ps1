Describe "Install-ServerRoleBaseline" {
    BeforeAll {
        function global:Get-WindowsFeature {}
        function global:Install-WindowsFeature {}
        $script:ScriptPath = Join-Path $PSScriptRoot ".." "scripts" "Install-ServerRoleBaseline.ps1"
    }

    Context "Feature already present" {
        It "Reports AlreadyInstalled without invoking Install-WindowsFeature" {
            Mock Get-WindowsFeature {
                return [PSCustomObject]@{ Name = "RSAT-AD-PowerShell"; Installed = $true }
            }
            Mock Install-WindowsFeature {}

            $results = & $script:ScriptPath -Features @("RSAT-AD-PowerShell")
            $results.Count | Should -Be 1
            $results[0].Status | Should -Be "AlreadyInstalled"
            Should -Invoke -CommandName Install-WindowsFeature -Times 0 -Exactly
        }
    }

    Context "Feature missing" {
        It "Invokes Install-WindowsFeature when feature is absent" {
            Mock Get-WindowsFeature {
                return [PSCustomObject]@{ Name = "BitLocker"; Installed = $false }
            }
            Mock Install-WindowsFeature {
                return [PSCustomObject]@{ Success = $true; RestartNeeded = $false }
            }

            $results = & $script:ScriptPath -Features @("BitLocker")
            $results.Count | Should -Be 1
            $results[0].Status | Should -Be "Installed"
            $results[0].Success | Should -Be $true
            Should -Invoke -CommandName Install-WindowsFeature -Times 1 -Exactly
        }
    }

    It "Requests only the two baseline features by default" {
        Mock Get-WindowsFeature { [PSCustomObject]@{ Installed = $true } }
        $results = & $script:ScriptPath
        $results.Count | Should -Be 2
        Should -Invoke -CommandName Get-WindowsFeature -Times 2 -Exactly
    }
}
