<#
.SYNOPSIS
    Provisions a Generation 2 Hyper-V virtual machine with dynamic memory and secure boot.
.DESCRIPTION
    Creates a new dynamic VHDX, initializes the VM with CPU and memory limits,
    connects to a virtual switch, and configures firmware baseline.
.PARAMETER VMName
    The name of the new virtual machine.
.PARAMETER VHDXPath
    The filesystem path where the VHDX will be created.
.PARAMETER VHDSizeBytes
    The maximum size of the virtual hard disk in bytes. Default 64GB.
.PARAMETER SwitchName
    The Hyper-V Virtual Switch name.
.PARAMETER MemoryStartupBytes
    The startup memory allocated in bytes. Default 4GB.
.PARAMETER ProcessorCount
    Virtual CPU count allocated. Default 2.
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param (
    [Parameter(Mandatory = $true)]
    [string]$VMName,

    [Parameter(Mandatory = $true)]
    [string]$VHDXPath,

    [Parameter(Mandatory = $false)]
    [int64]$VHDSizeBytes = 68719476736, # 64 GB

    [Parameter(Mandatory = $true)]
    [string]$SwitchName,

    [Parameter(Mandatory = $false)]
    [int64]$MemoryStartupBytes = 4294967296, # 4 GB

    [Parameter(Mandatory = $false)]
    [int]$ProcessorCount = 2
)

process {
    if ($PSCmdlet.ShouldProcess($VMName, "Provision Generation 2 Virtual Machine")) {
        try {
            # Create dynamic VHDX
            New-VHD -Path $VHDXPath -SizeBytes $VHDSizeBytes -Dynamic -ErrorAction Stop | Out-Null

            # Create VM
            New-VM -Name $VMName `
                   -MemoryStartupBytes $MemoryStartupBytes `
                   -Generation 2 `
                   -VHDPath $VHDXPath `
                   -SwitchName $SwitchName `
                   -ErrorAction Stop | Out-Null

            # Configure CPU
            Set-VMProcessor -VMName $VMName -Count $ProcessorCount -ErrorAction Stop | Out-Null

            # Enable Dynamic Memory
            Set-VMMemory -VMName $VMName -DynamicMemoryEnabled $true -ErrorAction Stop | Out-Null

            return [PSCustomObject]@{
                VMName         = $VMName
                Generation     = 2
                ProcessorCount = $ProcessorCount
                MemoryStartup  = $MemoryStartupBytes
                VHDXPath       = $VHDXPath
                SwitchName     = $SwitchName
                Status         = "Provisioned"
            }
        }
        catch {
            Write-Error "Failed to provision VM '$VMName': $($_.Exception.Message)"
            return [PSCustomObject]@{
                VMName = $VMName
                Status = "Failed"
                Error  = $_.Exception.Message
            }
        }
    }
}
