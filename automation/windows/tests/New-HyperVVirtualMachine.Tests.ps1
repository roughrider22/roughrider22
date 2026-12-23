Describe "New-HyperVVirtualMachine" {
    BeforeAll {
        function global:New-VHD {}
        function global:New-VM {}
        function global:Set-VMProcessor {}
        function global:Set-VMMemory {}
        $script:ScriptPath = Join-Path $PSScriptRoot ".." "scripts" "New-HyperVVirtualMachine.ps1"
    }

    It "Provisions VM and creates VHDX with configured CPU and memory" {
        Mock New-VHD {}
        Mock New-VM {}
        Mock Set-VMProcessor {}
        Mock Set-VMMemory {}

        $vmName = "SRV-APP-01"
        $vhdPath = "C:\Hyper-V\Virtual Hard Disks\SRV-APP-01.vhdx"
        $switchName = "vSwitch-Internal"

        $result = & $script:ScriptPath -VMName $vmName -VHDXPath $vhdPath -SwitchName $switchName -ProcessorCount 4

        $result.VMName | Should -Be $vmName
        $result.Generation | Should -Be 2
        $result.ProcessorCount | Should -Be 4
        $result.Status | Should -Be "Provisioned"

        Should -Invoke -CommandName New-VHD -Times 1 -Exactly
        Should -Invoke -CommandName New-VM -Times 1 -Exactly
        Should -Invoke -CommandName Set-VMProcessor -Times 1 -Exactly
        Should -Invoke -CommandName Set-VMMemory -Times 1 -Exactly
    }
}
